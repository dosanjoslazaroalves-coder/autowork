# -*- mode: python ; coding: utf-8 -*-
a = Analysis(
    ['app.py'],
    pathex=[],
    binaries=[],
    datas=[
        ('modules/dados/*.json', 'modules/dados'),
        ('models/piper/*.onnx*', 'models/piper'),
    ],
    hiddenimports=[
        'piper',
        'onnxruntime',
        'pyaudio',
        'speech_recognition',
        'sounddevice',
        'numpy',
        'scipy',
        'scipy.io',
        'scipy.io.wavfile',
        'pywinauto',
        'pywinauto.controls.uia_controls',
        'win32gui',
        'win32api',
        'win32process',
        'pythoncom',
        'google.genai',
        'dotenv',
    ],
    hookspath=[],
    runtime_hooks=[],
    excludes=[],
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, a.binaries, a.datas,
          name='AUTOWORK', console=True, icon=None)
