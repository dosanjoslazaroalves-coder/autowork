"""Copy installed dependency notices and record versions without any credentials."""
from pathlib import Path
import importlib.metadata as metadata
import json
import shutil

root=Path(__file__).resolve().parents[1]
output=root/'packaging/LICENSES';output.mkdir(parents=True,exist_ok=True)
names='piper-tts onnxruntime numpy sounddevice cffi PyAudio SpeechRecognition psutil PyAutoGUI requests tzdata fastapi starlette uvicorn pydantic pydantic-core Pillow pypdf openpyxl et-xmlfile defusedxml google-genai openai certifi urllib3 idna charset-normalizer anyio'.split()
items=[]
for name in names:
    try:
        dist=metadata.distribution(name)
    except metadata.PackageNotFoundError:
        continue
    copied=[]
    for item in dist.files or []:
        if '.dist-info' in str(item) and any(part.lower().startswith(('license','copying','notice','authors')) for part in item.parts):
            source=Path(dist.locate_file(item))
            if source.is_file():
                target=output/name/Path(*item.parts[1:]);target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source,target);copied.append(str(target.relative_to(output)))
    items.append({'name':name,'version':dist.version,'license_expression':dist.metadata.get('License-Expression'),
                  'license':dist.metadata.get('License'),'project_urls':dist.metadata.get_all('Project-URL',[]),'notices':copied})
(output/'DEPENDENCIES.json').write_text(json.dumps(items,ensure_ascii=False,indent=2),encoding='utf-8')
print(f'{len(items)} dependency records; notices copied to APP_AUTOWORK/packaging/LICENSES.')
