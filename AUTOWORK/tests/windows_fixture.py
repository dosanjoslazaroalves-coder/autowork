"""Janela Win32 de teste isolada; nunca usa documentos do usuário."""
import sys


def main():
    import win32gui
    import win32con
    import win32api
    titulo = sys.argv[1]
    classe = "AUTOWORKFixture" + str(win32api.GetCurrentProcessId())

    def eventos(hwnd, msg, wparam, lparam):
        if msg == win32con.WM_DESTROY:
            win32gui.PostQuitMessage(0)
            return 0
        if msg == win32con.WM_COMMAND and (wparam & 0xffff) == 101:
            win32gui.SetWindowText(texto, "Operação de teste confirmada")
            return 0
        return win32gui.DefWindowProc(hwnd, msg, wparam, lparam)

    wc = win32gui.WNDCLASS()
    wc.lpszClassName, wc.lpfnWndProc = classe, eventos
    wc.hInstance = win32api.GetModuleHandle(None)
    win32gui.RegisterClass(wc)
    hwnd = win32gui.CreateWindow(classe, titulo, win32con.WS_OVERLAPPEDWINDOW,
                                120, 120, 800, 600, 0, 0, wc.hInstance, None)
    texto = win32gui.CreateWindow("EDIT", "Conteúdo fictício AUTOWORK. Total: 42.",
        win32con.WS_CHILD | win32con.WS_VISIBLE | win32con.ES_MULTILINE | win32con.WS_BORDER,
        20, 20, 650, 200, hwnd, 100, wc.hInstance, None)
    win32gui.CreateWindow("BUTTON", "Confirmar teste", win32con.WS_CHILD | win32con.WS_VISIBLE,
                         20, 240, 180, 40, hwnd, 101, wc.hInstance, None)
    win32gui.CreateWindow("EDIT", "FICTICIO_NAO_PODE_SER_LIDO", win32con.WS_CHILD | win32con.WS_VISIBLE |
                         win32con.ES_PASSWORD, 20, 310, 250, 40, hwnd, 102, wc.hInstance, None)
    win32gui.ShowWindow(hwnd, win32con.SW_SHOW)
    print(hwnd, flush=True)
    win32gui.PumpMessages()


if __name__ == "__main__":
    main()
