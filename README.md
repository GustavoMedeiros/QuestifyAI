# 🚀 Sistema de Extração de Questões (PDF → JSON)

Transforme provas em PDF em **JSON estruturado automaticamente** com enunciado, alternativas e metadados.

---

## ✨ Funcionalidades

- 📄 Upload de PDFs
- 🧠 Extração automática de questões
- 🔤 Identificação de alternativas (A–E)
- 🖼️ Suporte a imagens no enunciado
- 🗂️ Armazenamento em MongoDB Atlas
- 🌐 API REST (FastAPI)
- 💻 Interface moderna (React)

---

## 🛠 Tecnologias

- **Backend:** Python + FastAPI
- **Frontend:** React
- **Banco de Dados:** MongoDB Atlas
- **IA (opcional):** OpenAI

---

## 📦 Estrutura do Projeto

```
project/
│
├── backend/
│   ├── server.py
│   ├── requirements.txt
│   ├── pipeline/
│
├── frontend/
│   ├── src/
│   ├── package.json
│
├── .env.example
├── README.md
```

---

## ⚙️ Configuração

### 1️⃣ Clone o repositório

```
git clone https://github.com/GustavoMedeiros/QuestifyAI.git
cd QuestifyAI
```

---

### 2️⃣ Configure as variáveis de ambiente

Crie um arquivo `.env` dentro da pasta `backend/` baseado no `.env.example`:

```
MONGO_URL=mongodb+srv://user:password@cluster.mongodb.net/
DB_NAME=academia-atena
OPENAI_API_KEY=sua_chave_aqui
CORS_ORIGINS=http://localhost:3000
```

---

## 🚀 Rodando o projeto

### 🔧 Backend (FastAPI)

```
cd backend

python -m venv venv
venv\Scripts\activate   # Windows

pip install -r requirements.txt

uvicorn server:app --reload
```

Servidor disponível em:
👉 http://localhost:8000

---

### 💻 Frontend (React)

```
cd frontend

yarn install
yarn start
```

Aplicação disponível em:
👉 http://localhost:3000

---

## 🧪 Teste de conexão com banco

Acesse:

```
http://localhost:8000/api/test-db
```

Se retornar:

```
{"status": "inserted"}
```

✅ MongoDB está funcionando corretamente.

---

## 📡 Principais endpoints

- `POST /api/extractions` → Enviar PDF
- `GET /api/extractions` → Listar extrações
- `GET /api/extractions/{id}` → Detalhes

---

## 🔐 Segurança

⚠️ Nunca suba seu `.env` para o GitHub.

Use sempre o `.env.example`.

---

## 💡 Possibilidades de upgrade

- Integração com IA para parsing avançado
- Classificação automática de dificuldade
- Correção automática (gabarito)
- Exportação para plataformas educacionais

---

## 🧑‍💻 Autor

Desenvolvido por **Gustavo Simon Medeiros**

---

## 📄 Licença

Uso privado / comercial sob autorização.