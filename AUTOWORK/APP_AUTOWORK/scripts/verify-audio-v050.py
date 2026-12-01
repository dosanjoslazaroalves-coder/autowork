"""Real local Piper/PCM, one-second microphone capture and synthetic-reference STT.

No human voice is claimed. The safe voice command uses known synthesized PCM,
the real Google recognizer and the real official executor in push-to-talk mode.
No Groq/Gemini credentials or user microphone recording is persisted.
"""
import io
import json
import os
from pathlib import Path
import re
import sys
import time
import wave

root=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(root));sys.path.insert(0,str(root/'APP_AUTOWORK/python'))
os.environ['GROQ_API_KEY']='';os.environ['GEMINI_API_KEY']='';os.environ['AUTOWORK_GEMINI_ELEGIVEL']='false'
# Native extensions are initialized on this main thread, matching the sidecar.
import numpy as np
import sounddevice
import speech_recognition as sr
from audio import tts
from audio.captura import ServicoCaptura
from audio.reconhecimento import ServicoReconhecimento
from audio_control import test_input
from core.servico_api import ServicoApi, _OuvinteApi
from core.orquestrador import Orquestrador

out=root/'APP_AUTOWORK/docs/mission07/audio-validation.json'
report={'kind':'real audio operations; synthetic STT reference; no human speech test', 'providers':'Groq/Gemini disabled'}
try:
    core=ServicoApi(tts_enabled=False)
    try:
        report['microphone']=test_input(core)
        report['microphone']['passed']=report['microphone']['blocks']>0
    except Exception as exc:
        report['microphone']={'passed':False,'error':str(exc)}
    levels=[];started=time.perf_counter()
    report['piper_playback']={'passed':bool(tts.falar_com_niveis('Autowork. Teste local de áudio concluído.',lambda level:levels.append((time.perf_counter(),level))))}
    report['piper_playback'].update(tts.obter_ultima_metrica())
    report['piper_playback']['peak_rms']=max((level for _,level in levels),default=0)
    active=[stamp for stamp,level in levels if level>0]
    report['piper_playback']['amplitude_callbacks_per_second']=len(active)/(active[-1]-active[0]) if len(active)>1 else None
    phrase='abrir calculadora'
    voice=tts._obter_voz();pcm=b''.join(chunk.audio_int16_bytes for chunk in voice.synthesize(phrase))
    audio=sr.AudioData(pcm,22050,2)
    recognizer=sr.Recognizer();recognizer.operation_timeout=8
    stt=ServicoReconhecimento(recognizer)
    start=time.perf_counter();transcript=stt.transcrever(audio)
    report['stt_synthetic']={'reference':phrase,'transcript':transcript,'elapsed_ms':(time.perf_counter()-start)*1000,
                             'audio_seconds':len(pcm)/44100,'passed':bool(transcript)}
    words=lambda value:re.findall(r'\w+',str(value).casefold())
    reference=words(phrase);actual=words(transcript);distance=list(range(len(actual)+1))
    for i,left in enumerate(reference,1):
        current=[i]
        for j,right in enumerate(actual,1):current.append(min(current[-1]+1,distance[j]+1,distance[j-1]+(left!=right)))
        distance=current
    report['stt_synthetic']['wer']=distance[-1]/len(reference)
    report['stt_synthetic']['warning']='Single synthesized reference; not human recognition accuracy or a representative WER benchmark.'
    # Only this narrow transcript is permitted to reach an operational executor.
    if transcript and words(transcript) in [words('abrir calculadora'),words('abrir a calculadora')]:
        class ReplayCapture:
            def capturar_com_niveis(self,callback):
                for start in range(0,len(pcm),1764):
                    samples=np.frombuffer(pcm[start:start+1764],dtype='<i2').astype(np.float32)
                    callback(float(np.sqrt(np.mean(samples*samples))))
                return audio
        listener=_OuvinteApi();orchestrator=Orquestrador(ReplayCapture(),stt,ouvinte=listener)
        orchestrator.push_to_talk=True;orchestrator._rodando=True;orchestrator._ciclo()
        response=listener.snapshot()['last_response']
        report['safe_voice_command']={'input':'synthetic Piper PCM replay, real recognizer, real executor',
                                      'status':response.get('status'),'action':response.get('acao'),
                                      'confirmed':response.get('confirmado'), 'final_state':listener.snapshot()['state'],
                                      'passed':response.get('status')=='sucesso' and response.get('confirmado') is True}
    else:
        report['safe_voice_command']={'passed':False,'limitation':'Reference not recognized exactly; no automation executed.'}
finally:
    out.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(report,ensure_ascii=False))
