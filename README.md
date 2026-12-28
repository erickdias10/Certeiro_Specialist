# Certeiro · Preparatório SCS-C03

App de estudo para a **AWS Certified Security – Specialty (SCS-C03)**, derivado do Certeiro DVA-C03. Autor: Erick Dias Pessoa · DIAS.

Conteúdo: 420 questões (197 de treino, 130 em 2 simulados reservados, 15 de fundamentos e 78 de base), 34 lições em 15 unidades, 15 mapas mentais, 5 laboratórios e plano diário até a prova.

## Diferenças em relação ao app de Developer

- Progresso separado: linha `progress_scs` na tabela `certeiro_kv`. Pode usar o mesmo banco sem misturar os dados.
- Serviço no Render: `certeiro-scs`. Cache do navegador: `certeiro-scs-v3`.
- Repositório: https://github.com/erickdias10/Certeiro_Specialist

## Publicar no Render

1. Envie estes arquivos ao repositório acima (branch `main`).
2. No Render: **New → Blueprint** → escolha o repositório.
3. Informe `SYNC_SECRET` (12 caracteres ou mais) e `DATABASE_URL` (Internal Database URL).
4. Abra o endereço, digite o código em **Aprender → Sincronizar entre aparelhos**.

O Postgres gratuito do Render expira 30 dias após a criação. Baixe o backup do progresso antes disso.

## Rodar localmente

```bash
docker build --target runtime -t certeiro-scs .
docker run --rm -p 8080:8080 certeiro-scs
```
