# Vídeos do dia

Página estática publicada no GitHub Pages. As regras de busca ficam em `channels.toml`.

## Publicar

1. Envie este projeto para um repositório GitHub na branch `main`.
2. Em **Settings → Pages → Build and deployment**, escolha **GitHub Actions** como fonte.
3. Em **Settings → Actions → General**, permita que Actions crie e publique páginas (se o GitHub pedir essa configuração).
4. Rode **Actions → Atualizar site de vídeos → Run workflow** para a primeira publicação.

Cada push na branch `main` busca os vídeos e publica uma versão atualizada do site. Também é possível iniciar a publicação manualmente pela aba Actions. Os resultados são gerados em `dist/` durante a execução e publicados como artefato do Pages; não são commits no repositório.

Edite `channels.toml` para mudar os canais e termos. O script procura termos no título e considera a data de publicação no fuso de São Paulo.

## Testar a geração local

```sh
source .venv/bin/activate
python -m pip install -r requirements.txt
python update_videos.py
python -m http.server 8000 --directory dist
```

Abra `http://localhost:8000`. O teste local precisa de acesso à internet para consultar os canais.
