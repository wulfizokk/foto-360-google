"""Página para gerar a foto 360 pelo navegador.

    uvicorn servidor:app --port 8000        e abra http://127.0.0.1:8000

Não tem login: deixe só no seu computador, ou ponha atrás de algo que peça senha.
"""
from typing import List

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import HTMLResponse, Response

from foto360 import abrir, gerar

MAX_FOTOS = 12
MAX_MB = 25  # por foto

app = FastAPI(title="Foto 360 para o Google")

PAGINA = """<!doctype html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Foto 360 para o Google</title>
<style>
  body { font: 16px/1.5 system-ui, sans-serif; background: #10110f; color: #f5f1e8; max-width: 480px; margin: 40px auto; padding: 0 20px; }
  h1 { font-size: 24px; }
  p { color: #b8b5ad; }
  form { display: grid; gap: 16px; margin-top: 24px; }
  input[type=file] { background: #1a1b19; border: 1px solid #3f403c; border-radius: 10px; padding: 12px; color: inherit; }
  button { background: #c7ff38; color: #151515; border: 0; border-radius: 10px; padding: 14px; font: inherit; font-weight: 700; cursor: pointer; }
  button:disabled { opacity: .5; cursor: default; }
  :focus-visible { outline: 2px solid #c7ff38; outline-offset: 2px; }
  a { color: #c7ff38; }
  img { max-width: 100%; margin-top: 16px; border-radius: 10px; }
</style>
</head>
<body>
<h1>Foto 360 para o Google</h1>
<p>Escolha as fotos: de 6 a 8 girando no lugar, na lente ultrawide (0.5x), mais 1 para cima e 1 para baixo.</p>
<form id="f">
  <input type="file" name="fotos" accept="image/jpeg,image/png" multiple required aria-label="Fotos">
  <label><input type="checkbox" name="esfera_completa" value="true"> As fotos cobrem o teto e o chão inteiros</label>
  <button>Gerar foto 360</button>
</form>
<div id="status" role="status"></div>
<script>
const f = document.getElementById('f'), status = document.getElementById('status'), botao = f.querySelector('button');
f.addEventListener('submit', async e => {
  e.preventDefault();
  botao.disabled = true;
  status.textContent = 'Juntando as fotos. Pode levar um minuto.';
  try {
    const r = await fetch('/gerar', { method: 'POST', body: new FormData(f) });
    if (!r.ok) {
      const erro = await r.json().catch(() => ({}));
      status.textContent = 'Erro: ' + (typeof erro.detail === 'string' ? erro.detail : r.statusText);
      return;
    }
    const url = URL.createObjectURL(await r.blob());
    const link = Object.assign(document.createElement('a'), { href: url, download: 'saida_360.jpg', textContent: 'Baixar a foto 360' });
    const img = Object.assign(document.createElement('img'), { src: url, alt: 'Panorama gerado' });
    status.replaceChildren(link, img);
  } catch (erro) {
    status.textContent = 'Não consegui falar com o servidor.';
  } finally {
    botao.disabled = false;
  }
});
</script>
</body>
</html>
"""


@app.get("/", response_class=HTMLResponse)
def inicio():
    return PAGINA


# def comum, e não async: a costura é pesada e assim roda fora do laço principal, sem travar os outros pedidos
@app.post("/gerar")
def gerar_360(fotos: List[UploadFile] = File(...), esfera_completa: bool = Form(False)):
    if not 2 <= len(fotos) <= MAX_FOTOS:
        raise HTTPException(400, f"Mande de 2 a {MAX_FOTOS} fotos.")
    imagens = []
    for foto in fotos:
        dados = foto.file.read(MAX_MB * 1024 * 1024 + 1)
        if len(dados) > MAX_MB * 1024 * 1024:
            raise HTTPException(413, f"{foto.filename} passa de {MAX_MB} MB.")
        try:
            imagens.append(abrir(dados, foto.filename))
        except ValueError as erro:
            raise HTTPException(400, str(erro))
    try:
        jpeg, _, _ = gerar(imagens, esfera_completa)
    except RuntimeError as erro:
        raise HTTPException(422, str(erro))
    return Response(jpeg, media_type="image/jpeg",
                    headers={"Content-Disposition": 'attachment; filename="saida_360.jpg"'})
