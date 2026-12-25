# foto-360-google

Junta fotos de celular numa **imagem 360** e grava nela os metadados que o Google usa para reconhecer foto 360 (Photo Sphere). Sem câmera 360 e sem assinatura.

*English: stitches phone photos into a 360 panorama and writes the Google Photo Sphere (GPano) metadata. CLI and web page.*

## Como tirar as fotos

1. Use a lente ultrawide (0.5x), com o celular deitado.
2. Fique parado e gire **no lugar**, tirando de 6 a 8 fotos até dar a volta.
3. Mais uma para cima e uma para baixo.

As fotos vizinhas precisam repetir uns 30% da cena. Se der erro, quase sempre é falta de sobreposição ou o braço que andou junto com o giro.

## Instalar

Precisa de Python 3.9+.

```bash
pip install -r requirements.txt
```

## Usar no terminal

```bash
python foto360.py 1.jpg 2.jpg 3.jpg 4.jpg 5.jpg 6.jpg cima.jpg baixo.jpg -o saida_360.jpg
```

Com celular, o topo e o chão raramente saem inteiros. A imagem é marcada como panorama parcial, e o visualizador deixa essa parte vazia. Se as suas fotos cobrem a esfera toda, use `--esfera-completa`.

## Usar pela página

```bash
uvicorn servidor:app --port 8000
```

Abra <http://127.0.0.1:8000>, escolha as fotos e baixe o resultado. A página não tem login: deixe só no seu computador ou ponha atrás de algo que peça senha.

## Testes

```bash
python -m unittest test_foto360
```

As fotos de teste são recortes de uma cena desenhada pelo próprio teste. Ele confere a costura, lê os metadados de volta e testa a página. Foto real de celular e envio para a ficha do Google **não** fazem parte do teste.

## Limites

- O programa supõe que as fotos deram a volta completa. Com menos que isso ele gera a imagem, mas ela aparece esticada no visualizador.
- Parede lisa, espelho e gente andando atrapalham a costura.

## Licença

MIT.
