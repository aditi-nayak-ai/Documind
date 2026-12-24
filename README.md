# DocuMind

DocuMind is a full-stack Retrieval-Augmented Generation (RAG) application that allows users to upload PDF documents, generate AI-powered summaries and key facts, and ask questions using natural language. JWT-based authentication ensures that each user's documents remain private.

**Live Demo:** [DocuMind](https://documind-murex.vercel.app/)

**Backend API:** [DocuMind API](https://documind-api-new.onrender.com/)

**API Documentation:** [Interactive API Docs](https://documind-api-new.onrender.com/docs)

## Features

- **PDF Processing:** Upload PDF documents and extract their text for processing.
- **AI Summaries:** Generate document summaries and extract key facts.
- **Document Q&A:** Ask natural-language questions about uploaded documents.
- **Semantic Search:** Retrieve relevant document chunks using vector similarity.
- **Streaming Responses:** Receive answers through a streaming API endpoint.
- **Authentication:** JWT-based registration, login, and logout.
- **Document Isolation:** Users can access and manage only their own documents.
- **Health Monitoring:** Check API availability and database connectivity.
- **Operational Metrics:** Retrieve application metrics through the stats endpoint.

## Application Screenshots

### 1. Login

Registered users can securely log in using their credentials.

**DocuMind Login**  <img width="1920" height="1080" alt="Login" src="https://github.com/user-attachments/assets/a2978f3a-e5e1-41ff-a7f8-a051e620a89b" />

### 2. Upload

Upload your login and chat screenshots to showcase the DocuMind authentication and AI chat interface.

**DocuMind Upload** <img width="1339" height="677" alt="Upload A PDF" src="https://github.com/user-attachments/assets/129ae644-58ab-4ac7-8b44-26f281c7d009" />


### 3. AI Chat

Upload a screenshot of the AI chat interface showing how users interact with uploaded PDF documents and receive AI-generated answers.

**DocuMind Chat**  <img width="1920" height="1080" alt="CHAT" src="https://github.com/user-attachments/assets/1b3b40d3-a3af-457a-87bf-1f8842404994" />


## How It Works

DocuMind uses a Retrieval-Augmented Generation pipeline to answer questions using the content of uploaded documents.

### 1. Document Ingestion

1. The user uploads a PDF through the React frontend.
2. FastAPI receives the file and extracts its text using `pypdf`.
3. Extracted text is divided into overlapping chunks of approximately 500 characters.
4. Google Gemini generates 3072-dimensional embeddings for the chunks.
5. Document chunks and their embeddings are stored in PostgreSQL using pgvector.

### 2. Question Answering

1. The user submits a question about an uploaded document.
2. The question is converted into an embedding.
3. pgvector performs cosine-similarity search to retrieve the three most relevant chunks.
4. The retrieved context is passed to Google Gemini.
5. Gemini generates an answer grounded in the retrieved document content.

## Technology Stack

| Layer | Technologies |
|---|---|
| Frontend | React 18, Vite, JavaScript |
| Backend | Python 3.11, FastAPI |
| Authentication | JWT, PyJWT, bcrypt |
| PDF Processing | pypdf |
| Embeddings | Google Gemini Embedding API |
| LLM | Google Gemini |
| Database | PostgreSQL, pgvector |
| Vector Search | Cosine Similarity, HNSW |
| Testing | Pytest, pytest-cov |
| Code Quality | Ruff |
| Deployment | Vercel, Render |
| CI | GitHub Actions |

## Project Structure

```text
.
├── backend/
│   ├── app/
│   │   ├── api.py
│   │   ├── auth.py
│   │   ├── chat_engine.py
│   │   ├── config.py
│   │   ├── database.py
│   │   ├── embeddings.py
│   │   ├── exceptions.py
│   │   ├── gemini_client.py
│   │   ├── llm.py
│   │   ├── logging_config.py
│   │   ├── metrics.py
│   │   ├── pdf_extraction.py
│   │   └── rag_service.py
│   ├── tests/
│   ├── requirements.txt
│   └── requirements-dev.txt
├── frontend/
│   ├── src/
│   ├── index.html
│   ├── package.json
│   ├── package-lock.json
│   ├── tailwind.config.js
│   └── vite.config.js
├── .github/
├── docker-compose.yml
└── README.md
```

## API Endpoints

| Method | Endpoint | Authentication | Description |
|---|---|---|---|
| POST | `/auth/register` | No | Register a new account |
| POST | `/auth/login` | No | Authenticate and receive a JWT |
| POST | `/auth/logout` | Yes | Revoke the current authentication token |
| GET | `/auth/me` | Yes | Retrieve current user information |
| GET | `/` | No | Check API availability |
| POST | `/ingest` | Yes | Upload and process a PDF |
| POST | `/query` | Yes | Ask questions about an owned document |
| POST | `/query/stream` | Yes | Receive streamed answers to document questions |
| GET | `/document/{doc_id}` | Yes | Retrieve saved document information |
| DELETE | `/document/{doc_id}` | Yes | Delete an owned document |
| GET | `/health` | No | Check server and database connectivity |
| GET | `/stats` | No | Retrieve operational metrics |

Interactive API documentation is available at `/docs` on the deployed backend.

### API Usage Examples

Replace the example credentials and document details with your own values.

**Register an account**

```bash
curl -X POST https://documind-api-new.onrender.com/auth/register \
  -H "Content-Type: application/json" \
  -d '{"email": "you@example.com", "password": "your-password"}'
```

**Upload a PDF**

```bash
curl -X POST https://documind-api-new.onrender.com/ingest \
  -H "Authorization: Bearer YOUR_ACCESS_TOKEN" \
  -F "file=@document.pdf"
```

**Query a document**

```bash
curl -X POST https://documind-api-new.onrender.com/query \
  -H "Authorization: Bearer YOUR_ACCESS_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"question": "What is the main argument?", "doc_id": "YOUR_DOCUMENT_ID"}'
```

## Testing and Code Quality

The backend test suite covers API endpoints, authentication, database operations, PDF extraction, document ingestion, and related functionality.

**Verified results:**

| Check | Result |
|---|---:|
| Automated tests passed | 128 |
| Backend test coverage | 82% |
| Ruff checks | Passed |

Run the backend tests from the repository root:

```bash
python -m pytest backend/tests -v --cov=app --cov-report=term-missing
```

Run Ruff:

```bash
python -m ruff check backend
```

## Performance Benchmarks

The following measurements were collected against the deployed backend.

**Backend:** `https://documind-api-new.onrender.com`

### API Response-Time Benchmark

The benchmark sent 50 sequential requests to each endpoint using a persistent HTTP session, after 5 warm-up requests per endpoint.

| Endpoint | Requests | Successful | Average Latency | P95 Latency |
|---|---:|---:|---:|---:|
| `/` | 50 | 50 | 130.83 ms | 151.82 ms |
| `/health` | 50 | 50 | 152.18 ms | 388.71 ms |
| `/stats` | 50 | 50 | 114.07 ms | 139.58 ms |

- **Total measured requests:** 150
- **Successful requests:** 150/150
- **Observed error rate:** 0%

These results represent sequential API response-time measurements. They are not a concurrent load test or an isolated database benchmark.

### First-Response Measurements

Two first-response measurements were recorded against the `/health` endpoint.

| Measurement | Response Time | HTTP Status |
|---|---:|---:|
| 1 | 4,547.65 ms | 200 |
| 2 | 882.68 ms | 200 |

Both responses reported a connected database.

These are observed first-response timings. They do not independently establish that either request followed a confirmed Render cold start.

## Local Setup

### Prerequisites

- Python 3.11 or later
- Node.js 18 or later
- PostgreSQL with the pgvector extension
- Google Gemini API key

### 1. Clone the Repository

```bash
git clone https://github.com/aditi-nayak-ai/Documind.git
cd Documind
```

### 2. Configure the Backend

Create and activate a virtual environment from the repository root:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Install backend dependencies:

```powershell
pip install -r backend/requirements-dev.txt
```

Configure the backend environment variables before starting the server.

Start the backend from the repository root:

```powershell
uvicorn app.api:app --app-dir backend --reload
```

The backend will be available at `http://localhost:8000`.

### 3. Configure the Frontend

Open a separate terminal from the repository root:

```powershell
cd frontend
npm install
```

Create a `.env.local` file inside the `frontend` directory:

```env
VITE_BACKEND_URL=http://localhost:8000
```

Start the frontend:

```powershell
npm run dev
```

The frontend will be available at the local URL displayed by Vite.

## Environment Variables

Configure the following variables for the backend:

| Variable | Description |
|---|---|
| `DATABASE_URL` | PostgreSQL connection string |
| `GEMINI_API_KEY` | Google Gemini API key |
| `JWT_SECRET_KEY` | Secret key used for JWT authentication |
| `ALLOWED_ORIGINS` | Frontend origins permitted by CORS |

**Backend configuration:** Set these variables in Render's dashboard or in a local backend `.env` file.

```env
DATABASE_URL=your_postgresql_connection_string
GEMINI_API_KEY=your_gemini_api_key
JWT_SECRET_KEY=your_generated_secret_key
ALLOWED_ORIGINS=https://documind-murex.vercel.app
```

**Frontend configuration:** Set `VITE_BACKEND_URL` in Vercel's dashboard or in the local `frontend/.env.local` file.

```env
VITE_BACKEND_URL=https://documind-api-new.onrender.com
```

Generate a secure JWT secret key using:

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

Do not commit API keys, database credentials, or secret values to Git.

## Known Limitations

- Scanned PDFs without an embedded text layer are not processed through OCR.
- Complex tables may lose some row and column relationships during text extraction.
- Summary and key-fact generation use approximately the first 15,000 characters of extracted text.
- Document Q&A uses the indexed document chunks for retrieval.
- Gemini API quotas, network issues, or service availability can affect AI-powered operations.
- Render free-tier service spin-down can increase response times after periods of inactivity.

## Author

**Aditi Nayak**

- GitHub: [aditi-nayak-ai](https://github.com/aditi-nayak-ai)
- LinkedIn: [aditinayak](https://linkedin.com/in/aditinayak)
- Portfolio: [aditi-nayak-ai.github.io/Portfolio](https://aditi-nayak-ai.github.io/Portfolio)
