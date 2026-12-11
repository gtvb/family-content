# Vídeos recentes

```sh
source .venv/bin/activate
python -m pip install -r requirements.txt  # necessário no Python 3.9
python cli.py
```

O CLI lista vídeos das últimas 24 horas, cria regras a partir de títulos e adiciona canais. Regras ficam em `channels.toml` como `include = ["frase"]`; o match ignora acentos e maiúsculas. Os feeds ficam em cache na memória enquanto o CLI está aberto; a opção 2 busca novamente. O site atualiza às 6h, 7h e 8h (horário de São Paulo), além de cada push na `main`.
