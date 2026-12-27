# datamosh

Datamosh entre dois vídeos: o movimento de B arrasta os pixels de A.

## Navegador
Abra `index.html` (precisa de WebCodecs). Até 1280 px e 12 s por vídeo.

## Terminal (8K)
Precisa de ffmpeg. Sai na resolução de A, a 30 fps.

    python3 datamosh.py a.mp4 b.mp4 saida.mp4 --bloom 60 --ponto 40 --eco 2
