#!/usr/bin/env python3
"""Junta fotos de celular num panorama 360 com os metadados que o Google usa para reconhecer imagem 360.

    python foto360.py giro1.jpg giro2.jpg ... giro6.jpg cima.jpg baixo.jpg -o saida_360.jpg

O recomendado são de 6 a 8 fotos girando no lugar, na lente ultrawide (0.5x), mais 1 para cima e 1 para baixo.
Se elas não cobrirem o teto e o chão, a imagem sai marcada como panorama parcial, que é o normal com
celular. Use --esfera-completa só quando as fotos cobrirem mesmo os 180 graus na vertical.
"""
import argparse
import sys
from pathlib import Path

import cv2
import numpy as np

MOTIVOS = {
    cv2.Stitcher_ERR_NEED_MORE_IMGS:
        "poucas fotos com sobreposição (as vizinhas precisam repetir uns 30% da cena)",
    cv2.Stitcher_ERR_HOMOGRAPHY_EST_FAIL:
        "não achei pontos em comum entre as fotos: falta sobreposição, a parede é lisa demais ou algo se mexeu",
    cv2.Stitcher_ERR_CAMERA_PARAMS_ADJUST_FAIL:
        "o giro não foi em torno de um ponto fixo: gire o celular no lugar, sem andar nem esticar o braço",
}


def abrir(dados, nome="foto"):
    """Bytes de um JPG ou PNG -> imagem do OpenCV."""
    img = cv2.imdecode(np.frombuffer(dados, dtype=np.uint8), cv2.IMREAD_COLOR) if dados else None
    if img is None:
        raise ValueError(f"não consegui ler a imagem: {nome}")
    return img


def costurar(imagens):
    if len(imagens) < 2:
        raise ValueError("preciso de pelo menos 2 fotos com sobreposição")
    status, pano = cv2.Stitcher_create(cv2.Stitcher_PANORAMA).stitch(imagens)
    if status != cv2.Stitcher_OK:
        raise RuntimeError("não deu para juntar: " + MOTIVOS.get(status, f"erro {status} do OpenCV"))
    return pano


def medidas(largura, altura, esfera_completa=False):
    """Tamanho da esfera inteira e onde o panorama fica dentro dela, em pixels.

    A esfera inteira tem sempre o dobro de largura em relação à altura (360 x 180 graus). O panorama entra
    centralizado, e a esfera cresce se ele for mais alto que a metade da própria largura.
    """
    if esfera_completa:
        return {"esfera_l": largura, "esfera_a": altura, "esquerda": 0, "topo": 0}
    esfera_a = max(largura // 2, altura)
    esfera_l = max(largura, esfera_a * 2)
    return {"esfera_l": esfera_l, "esfera_a": esfera_a,
            "esquerda": (esfera_l - largura) // 2, "topo": (esfera_a - altura) // 2}


def xmp(largura, altura, m, fotos):
    """Pacote XMP com os campos GPano (Photo Sphere)."""
    return f'''<?xpacket begin="\ufeff" id="W5M0MpCehiHzreSzNTczkc9d"?>
<x:xmpmeta xmlns:x="adobe:ns:meta/">
 <rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">
  <rdf:Description rdf:about=""
    xmlns:GPano="http://ns.google.com/photos/1.0/panorama/"
    GPano:UsePanoramaViewer="True"
    GPano:ProjectionType="equirectangular"
    GPano:CroppedAreaImageWidthPixels="{largura}"
    GPano:CroppedAreaImageHeightPixels="{altura}"
    GPano:FullPanoWidthPixels="{m['esfera_l']}"
    GPano:FullPanoHeightPixels="{m['esfera_a']}"
    GPano:CroppedAreaLeftPixels="{m['esquerda']}"
    GPano:CroppedAreaTopPixels="{m['topo']}"
    GPano:SourcePhotosCount="{fotos}"/>
 </rdf:RDF>
</x:xmpmeta>
<?xpacket end="w"?>'''


def por_xmp(jpeg, pacote):
    """Põe o pacote XMP logo no começo do JPEG, sem regravar a imagem."""
    if jpeg[:2] != b"\xff\xd8":
        raise ValueError("isto não é um JPEG")
    corpo = b"http://ns.adobe.com/xap/1.0/\x00" + pacote.encode("utf-8")
    return jpeg[:2] + b"\xff\xe1" + (len(corpo) + 2).to_bytes(2, "big") + corpo + jpeg[2:]


def gerar(imagens, esfera_completa=False):
    """Lista de imagens do OpenCV -> (bytes do JPEG 360, largura, altura)."""
    pano = costurar(imagens)
    altura, largura = pano.shape[:2]
    ok, buf = cv2.imencode(".jpg", pano, [cv2.IMWRITE_JPEG_QUALITY, 95])
    if not ok:
        raise RuntimeError("não consegui gravar o JPEG")
    m = medidas(largura, altura, esfera_completa)
    return por_xmp(buf.tobytes(), xmp(largura, altura, m, len(imagens))), largura, altura


def main():
    ap = argparse.ArgumentParser(description="Junta fotos num panorama 360 com metadados do Google")
    ap.add_argument("fotos", nargs="+", help="as fotos, na ordem do giro")
    ap.add_argument("-o", "--saida", default="saida_360.jpg")
    ap.add_argument("--esfera-completa", action="store_true", help="as fotos cobrem também o teto e o chão inteiros")
    a = ap.parse_args()
    try:
        imagens = [abrir(Path(f).read_bytes(), f) for f in a.fotos]
        print(f"Juntando {len(imagens)} fotos...")
        jpeg, largura, altura = gerar(imagens, a.esfera_completa)
    except (OSError, ValueError, RuntimeError) as erro:
        sys.exit(f"Erro: {erro}")
    Path(a.saida).write_bytes(jpeg)
    print(f"Pronto: {a.saida} ({largura}x{altura}, {len(jpeg) // 1024} KB)")


if __name__ == "__main__":
    main()
