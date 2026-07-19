<div align="center">
  <h1>🎓 Patshala AI</h1>
  <p><strong>Transform Any PDF Into A Personal AI Teacher</strong></p>

  <p>
    <a href="https://github.com/KairamAkshay/patshala-ai/stargazers"><img src="https://img.shields.io/github/stars/KairamAkshay/patshala-ai?style=for-the-badge&color=yellow" alt="Stars" /></a>
    <a href="https://github.com/KairamAkshay/patshala-ai/issues"><img src="https://img.shields.io/github/issues/KairamAkshay/patshala-ai?style=for-the-badge&color=red" alt="Issues" /></a>
    <a href="https://github.com/KairamAkshay/patshala-ai/blob/main/LICENSE"><img src="https://img.shields.io/github/license/KairamAkshay/patshala-ai?style=for-the-badge&color=blue" alt="License" /></a>
  </p>

  <p>
    <a href="#features">Features</a> •
    <a href="#architecture">Architecture</a> •
    <a href="#getting-started">Getting Started</a> •
    <a href="#project-structure">Project Structure</a> •
    <a href="#contributing">Contributing</a>
  </p>
</div>

<br/>

Patshala AI is a next-generation, AI-powered learning platform designed to democratize education. Simply upload any PDF document, and Patshala AI will instantly study it and generate a fully interactive, structured learning experience tailored to you—complete with chapters, lessons, key concepts, quizzes, and a personal AI tutor.

---

## ✨ Features

- 📄 **Instant PDF Processing**: Upload textbooks, research papers, or manuals and convert them into structured courses.
- 🧠 **Smart Extraction**: Automatically generates clear learning objectives, prerequisites, and a logical course structure.
- 💬 **Personal AI Tutor**: Context-aware conversational AI that can answer questions specifically based on your document.
- 📝 **Auto-Generated Quizzes**: Test your knowledge with dynamically generated quizzes based on the material.
- 🔍 **Semantic Search**: Quickly locate exact passages and concepts across your entire document library.
- 🎨 **Premium UI/UX**: Built with a beautiful, responsive, and accessible interface utilizing Tailwind CSS and Framer Motion.

---

## 🏗 Architecture

Patshala AI is built on a modern, robust tech stack designed for speed, scalability, and seamless AI integration.

```mermaid
graph TD;
    Client[Next.js Frontend] <--> API[FastAPI Backend];
    API <--> Supabase[(Supabase PostgreSQL)];
    API <--> Auth[Supabase Auth];
    API <--> Storage[Supabase Storage];
    API <--> AI[Groq API / Llama 3.3];
    API <--> FAISS[(FAISS Vector Store)];
```

### Tech Stack

| Category | Technologies |
|----------|-------------|
| **Frontend** | Next.js 15, React 19, TypeScript, Tailwind CSS, shadcn/ui, Zustand, React Query |
| **Backend** | FastAPI, Python 3.11+, SQLAlchemy, Pydantic, PyMuPDF |
| **Database & Auth** | Supabase (PostgreSQL), Google OAuth, Magic Links |
| **AI & Embeddings** | Groq API (Llama 3.3 70B), BAAI/bge-small-en-v1.5, FAISS, tiktoken |

---

## 🚀 Getting Started

Follow these instructions to get a copy of the project up and running on your local machine for development and testing.

### Prerequisites

Ensure you have the following installed:
- [Node.js](https://nodejs.org/) (v20.9 or higher)
- [Python](https://www.python.org/) (v3.11 or higher)
- A [Supabase](https://supabase.com/) Project
- A [Groq](https://groq.com/) API Key

### Installation

1. **Clone the repository**
   ```bash
   git clone https://github.com/KairamAkshay/patshala-ai.git
   cd patshala-ai
   ```

2. **Environment Variables**
   ```bash
   cp .env.example .env
   ```
   *Fill in your Supabase and Groq credentials in the newly created `.env` file.*

3. **Backend Setup**
   Open a terminal and set up the Python environment:
   ```bash
   cd backend
   python -m venv .venv
   
   # Activate the virtual environment
   # Windows:
   .venv\Scripts\activate
   # macOS/Linux:
   # source .venv/bin/activate
   
   pip install -r requirements.txt
   alembic upgrade head
   uvicorn app.main:app --reload --port 8000
   ```

4. **Frontend Setup**
   Open a new terminal and set up the Next.js application:
   ```bash
   cd frontend
   npm install
   npm run dev
   ```

### Accessing the App
- **Web App**: [http://localhost:3000](http://localhost:3000)
- **Backend API Docs**: [http://localhost:8000/docs](http://localhost:8000/docs)

---

## 📂 Project Structure

```text
patshala-ai/
├── frontend/               # Next.js client application
│   ├── src/app/            # App router pages
│   ├── src/components/     # Reusable UI components
│   └── src/lib/            # Utilities and API clients
├── backend/                # FastAPI backend server
│   ├── app/api/            # Route handlers
│   ├── app/core/           # Config and dependencies
│   ├── app/models/         # SQLAlchemy database models
│   └── app/services/       # AI, Parsing, and Business logic
├── prompts/                # LLM System Prompts
└── docs/                   # Additional documentation
```

---

## 📸 Screenshots

*(Replace these placeholders with actual screenshots of your application before publishing)*

<div align="center">
  <img src="https://via.placeholder.com/800x450.png?text=Dashboard+Screenshot" alt="Dashboard" width="800"/>
  <br/>
  <em>The Patshala AI Dashboard</em>
</div>

---

## 🤝 Contributing

Contributions are what make the open source community such an amazing place to learn, inspire, and create. Any contributions you make are **greatly appreciated**.

1. Fork the Project
2. Create your Feature Branch (`git checkout -b feature/AmazingFeature`)
3. Commit your Changes (`git commit -m 'Add some AmazingFeature'`)
4. Push to the Branch (`git push origin feature/AmazingFeature`)
5. Open a Pull Request

---

## 📄 License

Distributed under the MIT License. See `LICENSE` for more information.

---
<div align="center">
  <p>Built with ❤️ for the future of education.</p>
</div>
