# SisVet Promissão

Sistema de gestão do setor de Zoonoses da Prefeitura de Promissão-SP: tutores, animais, atendimentos, castrações, visitas, vacinação antirrábica, documentos e relatórios (inclusive em Word).

Feito com Python 3.12, Django 6.0 e PostgreSQL.

## Instalação (Windows)

### 1. Programas necessários

- **Python 3.12**: https://www.python.org/downloads/ (no instalador, marque **"Add python.exe to PATH"**)
- **PostgreSQL** (versão 16 ou mais nova): https://www.postgresql.org/download/windows/ (guarde a senha do usuário `postgres` definida na instalação)
- **Git** (opcional, só para baixar com `git clone`): https://git-scm.com/

### 2. Baixar o projeto

Com Git:

```
git clone https://github.com/GabrielWellington/sisvet.git
cd sisvet
```

Sem Git: no GitHub, clique em **Code → Download ZIP**, extraia e abra um terminal (cmd) dentro da pasta extraída.

### 3. Criar o banco de dados

Abra o **SQL Shell (psql)**, que vem com o PostgreSQL, entre com a senha do `postgres` e rode:

```sql
CREATE DATABASE sisvet;
```

### 4. Criar o arquivo `.env`

Copie o `.env.example` para um arquivo chamado `.env` e preencha:

```
copy .env.example .env
notepad .env
```

- `SECRET_KEY`: gere uma com o comando indicado no próprio arquivo.
- `DB_PASSWORD`: a senha do `postgres`.
- Os demais valores já servem para uso local.

### 5. Instalar as dependências e preparar o sistema

Na pasta do projeto:

```
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py configurar_acessos
python manage.py createsuperuser
```

- `migrate` cria as tabelas.
- `configurar_acessos` cria os grupos **Administração** e **Veterinária** com as permissões de cada um.
- `createsuperuser` cria o usuário administrador. Depois, pelo painel, cadastre os demais usuários e escolha o perfil de cada um.

### 6. Iniciar

```
venv\Scripts\activate
python manage.py runserver 0.0.0.0:8000
```

Acesse http://127.0.0.1:8000 no navegador e entre com o usuário criado.

O `SisVet.bat` faz isso com dois cliques, desde que as dependências estejam instaladas no Python que está no PATH (sem o `venv`).

Para acessar de outros computadores da rede: acrescente o IP desta máquina em `ALLOWED_HOSTS` no `.env`, libere a porta 8000 no firewall do Windows e acesse `http://<IP>:8000`.

## Testes

```
python manage.py test --settings=config.settings_test
```

Usa um banco SQLite em memória, sem tocar no PostgreSQL. Resultado esperado: 70 testes aprovados.

## Observação

Esta versão roda com o servidor de desenvolvimento do Django (`runserver`) e `DEBUG=True`, adequada para uso em rede interna ou demonstração. Não a exponha na internet nessa configuração.
