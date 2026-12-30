use serde::{Deserialize, Serialize};
use std::{fs, io, path::Path, ptr, slice};
use windows_sys::Win32::{
    Foundation::LocalFree,
    Security::Cryptography::{
        CryptProtectData, CryptUnprotectData, CRYPT_INTEGER_BLOB, CRYPTPROTECT_UI_FORBIDDEN,
    },
};

#[derive(Deserialize, Serialize)]
pub struct SavedSession {
    pub user_id: String,
    pub refresh_token: String,
}

pub fn read(path: &Path) -> io::Result<Option<SavedSession>> {
    let encrypted = match fs::read(path) {
        Ok(value) => value,
        Err(error) if error.kind() == io::ErrorKind::NotFound => return Ok(None),
        Err(error) => return Err(error),
    };
    let serialized = dpapi(&encrypted, false)?;
    serde_json::from_slice(&serialized)
        .map(Some)
        .map_err(io::Error::other)
}

pub fn write(path: &Path, session: &SavedSession) -> io::Result<()> {
    let serialized = serde_json::to_vec(session)?;
    let encrypted = dpapi(&serialized, true)?;
    let temporary = path.with_extension("new");
    fs::create_dir_all(path.parent().expect("diretório da sessão"))?;
    fs::write(&temporary, encrypted)?;
    // Keep the last working refresh token if writing its replacement fails.
    fs::rename(temporary, path)
}

pub fn clear(path: &Path) -> io::Result<()> {
    for file in [path.with_extension("new"), path.to_path_buf()] {
        match fs::remove_file(file) {
            Ok(()) => {}
            Err(error) if error.kind() == io::ErrorKind::NotFound => {}
            Err(error) => return Err(error),
        }
    }
    Ok(())
}

fn dpapi(bytes: &[u8], protect: bool) -> io::Result<Vec<u8>> {
    let input = CRYPT_INTEGER_BLOB {
        cbData: u32::try_from(bytes.len()).map_err(io::Error::other)?,
        pbData: bytes.as_ptr().cast_mut(),
    };
    let mut output = CRYPT_INTEGER_BLOB {
        cbData: 0,
        pbData: ptr::null_mut(),
    };
    // DPAPI uses the current Windows user when CRYPTPROTECT_LOCAL_MACHINE is omitted.
    // The API treats the input bytes as read-only and owns its output until LocalFree.
    unsafe {
        let flags = CRYPTPROTECT_UI_FORBIDDEN;
        let success = if protect {
            CryptProtectData(
                &input,
                ptr::null(),
                ptr::null(),
                ptr::null(),
                ptr::null(),
                flags,
                &mut output,
            )
        } else {
            CryptUnprotectData(
                &input,
                ptr::null_mut(),
                ptr::null(),
                ptr::null(),
                ptr::null(),
                flags,
                &mut output,
            )
        };
        if success == 0 {
            return Err(io::Error::last_os_error());
        }
        let data = if output.cbData == 0 {
            Vec::new()
        } else {
            slice::from_raw_parts(output.pbData, output.cbData as usize).to_vec()
        };
        LocalFree(output.pbData.cast());
        Ok(data)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use uuid::Uuid;

    #[test]
    fn protected_session_can_be_replaced_and_removed() {
        let directory =
            std::env::temp_dir().join(format!("autowork-session-test-{}", Uuid::new_v4()));
        let path = directory.join("session.bin");
        let mut session = SavedSession {
            user_id: Uuid::new_v4().to_string(),
            refresh_token: "initial-test-refresh-token".into(),
        };
        assert!(read(&path).unwrap().is_none());
        write(&path, &session).unwrap();
        let bytes = fs::read(&path).unwrap();
        assert!(!bytes
            .windows(session.refresh_token.len())
            .any(|value| value == session.refresh_token.as_bytes()));
        session.refresh_token = "rotated-test-refresh-token".into();
        write(&path, &session).unwrap();
        let restored = read(&path).unwrap().unwrap();
        assert_eq!(restored.user_id, session.user_id);
        assert_eq!(restored.refresh_token, session.refresh_token);
        clear(&path).unwrap();
        assert!(read(&path).unwrap().is_none());
        fs::remove_dir(directory).unwrap();
    }
}
