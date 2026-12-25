"""python -m unittest test_foto360 -v

As fotos de teste são recortes com sobreposição de uma cena desenhada aqui mesmo.
"""
import re
import unittest
import xml.etree.ElementTree as ET

import cv2
import numpy as np

import foto360

try:
    from fastapi.testclient import TestClient
    import servidor
except ImportError:
    TestClient = None


def cena(largura=1600, altura=420):
    sorte = np.random.default_rng(7)
    img = np.full((altura, largura, 3), 235, np.uint8)
    for _ in range(700):
        x, y = int(sorte.integers(0, largura)), int(sorte.integers(0, altura))
        cor = tuple(int(c) for c in sorte.integers(0, 220, 3))
        t = int(sorte.integers(6, 34))
        if sorte.random() < 0.5:
            cv2.rectangle(img, (x, y), (x + t, y + t), cor, -1)
        else:
            cv2.circle(img, (x, y), t // 2, cor, -1)
    return cv2.GaussianBlur(img, (3, 3), 0)


def recortes(img, n=4, largura=640):
    passo = (img.shape[1] - largura) // (n - 1)
    return [img[:, i * passo:i * passo + largura].copy() for i in range(n)]


def campos(jpeg):
    """Lê de volta os campos GPano do primeiro segmento do JPEG."""
    assert jpeg[2:4] == b"\xff\xe1"
    corpo = jpeg[6:4 + int.from_bytes(jpeg[4:6], "big")].split(b"\x00", 1)[1].decode("utf-8")
    raiz = ET.fromstring(re.sub(r"<\?xpacket.*?\?>", "", corpo).strip())
    desc = raiz.find(".//{http://www.w3.org/1999/02/22-rdf-syntax-ns#}Description")
    return {k.split("}")[1]: v for k, v in desc.attrib.items() if "panorama" in k}


class Medidas(unittest.TestCase):
    def conferir(self, largura, altura):
        m = foto360.medidas(largura, altura)
        self.assertEqual(m["esfera_l"], 2 * m["esfera_a"])
        self.assertLessEqual(m["esquerda"] + largura, m["esfera_l"])
        self.assertLessEqual(m["topo"] + altura, m["esfera_a"])
        self.assertGreaterEqual(min(m["esquerda"], m["topo"]), 0)
        return m

    def test_panorama_largo(self):
        self.assertEqual(self.conferir(4000, 1000), {"esfera_l": 4000, "esfera_a": 2000, "esquerda": 0, "topo": 500})

    def test_panorama_alto_cabe_na_esfera(self):
        """Mais alto que metade da largura: a esfera cresce em vez de ficar menor que a própria foto."""
        self.assertEqual(self.conferir(3000, 2000), {"esfera_l": 4000, "esfera_a": 2000, "esquerda": 500, "topo": 0})

    def test_esfera_completa(self):
        self.assertEqual(foto360.medidas(4000, 2000, True), {"esfera_l": 4000, "esfera_a": 2000, "esquerda": 0, "topo": 0})


class Geracao(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fotos = recortes(cena())
        cls.jpeg, cls.largura, cls.altura = foto360.gerar(cls.fotos)

    def test_junta_as_fotos(self):
        self.assertGreater(self.largura, 640 * 1.5)

    def test_jpeg_continua_abrindo(self):
        img = foto360.abrir(self.jpeg)
        self.assertEqual(img.shape[:2], (self.altura, self.largura))

    def test_metadados_batem_com_a_imagem(self):
        c = campos(self.jpeg)
        self.assertEqual(c["ProjectionType"], "equirectangular")
        self.assertEqual((int(c["CroppedAreaImageWidthPixels"]), int(c["CroppedAreaImageHeightPixels"])), (self.largura, self.altura))
        self.assertEqual(int(c["FullPanoWidthPixels"]), 2 * int(c["FullPanoHeightPixels"]))
        self.assertEqual(c["SourcePhotosCount"], "4")

    def test_fotos_sem_nada_em_comum(self):
        lisas = [np.full((400, 600, 3), c, np.uint8) for c in (40, 200)]
        with self.assertRaisesRegex(RuntimeError, "não deu para juntar"):
            foto360.gerar(lisas)

    def test_arquivo_que_nao_e_imagem(self):
        for dados in (b"", b"isto nao e uma foto"):
            with self.assertRaisesRegex(ValueError, "não consegui ler"):
                foto360.abrir(dados, "nota.txt")


@unittest.skipUnless(TestClient, "fastapi não instalado")
class Servidor(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.http = TestClient(servidor.app)
        cls.arquivos = [("fotos", (f"{i}.jpg", cv2.imencode(".jpg", f)[1].tobytes(), "image/jpeg"))
                        for i, f in enumerate(recortes(cena()))]

    def test_pagina(self):
        self.assertIn("Foto 360", self.http.get("/").text)

    def test_gera(self):
        r = self.http.post("/gerar", files=self.arquivos)
        self.assertEqual(r.status_code, 200, r.text[:200] if r.status_code != 200 else "")
        self.assertEqual(campos(r.content)["SourcePhotosCount"], "4")

    def test_recusas(self):
        self.assertEqual(self.http.post("/gerar", files=self.arquivos[:1]).status_code, 400)
        self.assertEqual(self.http.post("/gerar", files=self.arquivos * 4).status_code, 400)
        ruim = [("fotos", ("a.jpg", b"nada", "image/jpeg")), self.arquivos[0]]
        self.assertEqual(self.http.post("/gerar", files=ruim).status_code, 400)


if __name__ == "__main__":
    unittest.main()
