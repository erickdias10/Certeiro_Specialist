# Certeiro · Preparatório SCS-C03

App de estudo para a **AWS Certified Security – Specialty (SCS-C03)**, derivado do Certeiro DVA-C03. Autor: Erick Dias Pessoa · DIAS.

Conteúdo: 171 questões novas (19 de ordenação ou associação), 78 de base, 27 lições em 13 unidades, 15 mapas mentais, 5 laboratórios e prova simulada de 65 questões em 170 minutos.

## Diferenças em relação ao app de Developer

- Progresso separado: linha `progress_scs` na tabela `certeiro_kv`. Pode usar o mesmo banco sem misturar os dados.
- Serviço no Render: `certeiro-scs`. Cache do navegador: `certeiro-scs-v1`.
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
