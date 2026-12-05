# 🚀 Crack My DSA (CodePrep AI)

> **An Intelligent RAG-Driven Company Interview Assistant & Comprehensive Strivers A2Z DSA Sheet Platform**

[![Live Application](https://img.shields.io/badge/Live%20Demo-crackmydsa.onrender.com-38bdf8?style=for-the-badge&logo=render)](https://crackmydsa.onrender.com)
[![React](https://img.shields.io/badge/Frontend-React%2018%20%7C%20Vite%205-61DAFB?style=for-the-badge&logo=react)](https://react.dev)
[![FastAPI](https://img.shields.io/badge/Backend-FastAPI%20%7C%20Python%203.10+-009688?style=for-the-badge&logo=fastapi)](https://fastapi.tiangolo.com)
[![Google Gemini](https://img.shields.io/badge/AI%2FLLM-Google%20Gemini%20RAG-4285F4?style=for-the-badge&logo=google)](https://ai.google.dev)
[![ChromaDB](https://img.shields.io/badge/VectorStore-ChromaDB-FF6600?style=for-the-badge)](https://www.trychroma.com)
[![Supabase](https://img.shields.io/badge/Database-Supabase%20PostgreSQL-3ECF8E?style=for-the-badge&logo=supabase)](https://supabase.com)

---

## 📌 Executive Overview

**Crack My DSA** (CodePrep AI) is an end-to-end, production-grade Data Structures & Algorithms learning platform and RAG-powered interview preparation suite. Designed specifically for software engineering candidates aiming for top tech companies (Google, Meta, Amazon, Microsoft, Netflix, Apple, Uber, Stripe, etc.), the platform bridges the gap between structured algorithmic problem sheets and real-world company-wise interview frequency analytics.

The application combines **Retrieval-Augmented Generation (RAG)** over structured LeetCode company-wise metadata with the complete **Strivers A2Z DSA Sheet** (16 structured modules, 400+ curated problems, theory benchmarks, complexity analysis, multi-language code solutions, and an interactive AI doubt solver).

---

## ✨ Key Features & Capabilities

### 🔍 1. RAG-Driven Company & Topic AI Assistant
- **Targeted Vector Search**: Filter LeetCode problems by top tech companies (*Google, Meta, Amazon, Microsoft, Netflix, Apple*), DSA topic (*Arrays, DP, Graphs, Binary Search, Trees, etc.*), difficulty (*Easy, Medium, Hard*), and recency (*All-Time, Last 30 Days, Last 6 Months*).
- **RAG Context Retrieval**: Semantic and metadata-filtered retrieval leveraging **ChromaDB** and **Google Gemini Embeddings** (`text-embedding-004`), delivering exact problem frequencies, interview occurrence stats, and solution strategies.
- **Context-Aware LLM Generation**: Powered by **Google Gemini 1.5 Pro / 2.0 Flash**, generating detailed algorithmic breakdowns, edge cases, and code solutions with Markdown rendering and LaTeX math formatting.

### 📚 2. Strivers A2Z DSA Sheet Roadmap (16 Core Modules)
Full interactive sheet covering all 16 core DSA topic modules:
1. **Learn the Basics** (C++/Java/Python syntax, Time/Space Complexity, Recursion, Hashing)
2. **Learn Important Sorting Techniques** (Bubble, Selection, Insertion, Merge, Quick, Counting)
3. **Solve Problems on Arrays** (Easy, Medium, Hard patterns like Kadane's, 3Sum, Pascal's Triangle)
4. **Binary Search** (1D Arrays, 2D Matrices, Search Space Optimization)
5. **Strings** (Basic & Medium String Manipulation, Palindromes, Anagrams)
6. **Learn LinkedList** (Single, Double, Circular, Cycle Detection, Reversal)
7. **Recursion & Backtracking** (Subsets, Combinations, N-Queens, Sudoku Solver)
8. **Bit Manipulation** (Bitwise Operators, Single Number, Subsets generation)
9. **Stack and Queues** (Prefix/Infix/Postfix, Monotonic Stack, Sliding Window Maximum)
10. **Sliding Window & Two Pointers** (Constant & Variable Window, Substring Search)
11. **Heaps / Priority Queues** (Kth Largest, Merge K Sorted Lists, Median in Data Stream)
12. **Greedy Algorithms** (N Meetings, Job Sequencing, Fractional Knapsack)
13. **Binary Trees & Binary Search Trees** (Traversals, Height, Diameter, LCA, BST Validation)
14. **Graphs** (BFS, DFS, Dijkstra, Bellman-Ford, Floyd-Warshall, Topological Sort, Disjoint Set Union)
15. **Dynamic Programming** (1D, 2D Grid, Subset Sum, LCS, LIS, Matrix Chain Multiplication)
16. **Tries** (Prefix Tree, Word Search II, Maximum XOR Pair)

### 📖 3. In-Depth Topic Theory Guides & YouTube Tutorials
- **Algorithmic Foundations**: Deep dive theory guides with visual ASCII/SVG logic diagrams and space/time complexity benchmarks.
- **Curated YouTube Tutorials**: Direct, 1-click video recommendation links to top-tier algorithmic tutorials (NeetCode, Striver, TakeUForward).

### 💻 4. Interactive Problem Stream & Multi-Language Solutions
- **Multi-Language Solutions**: Toggle solution code between **C++**, **Java**, and **Python**.
- **1-Click Clipboard Copying**: Code blocks with syntax highlighting (VS Code Dark Plus style) and one-click copy buttons.
- **Inline AI Doubt Solver**: Ask contextual private questions under any specific problem (e.g., *"Explain line 14 loop condition in Java"* or *"Why do we use two pointers here instead of DP?"*).
- **Progress Checkboxes**: Mark problems as solved with real-time state synchronization to Supabase database.

### 📊 5. Syncable LeetCode Analytics Dashboard
- **Profile Synchronization**: Input your official LeetCode username to sync profile statistics.
- **Metrics & Breakdown**: Displays Total Solved count, Easy / Medium / Hard problem breakdown, and company frequency distribution.
- **Paginated Solved Questions Log**: Solved problems table with **20 items per page**, page tracking (`Page X of Y`), and direct LeetCode links.

### 🎬 6. Interactive 9-Step Feature Tour (Mobile & Desktop)
- **Guided Onboarding**: Walkthrough covering Past Chats $\rightarrow$ Target Company Filters $\rightarrow$ AI Assistant Query Demo $\rightarrow$ Code Explanation Demo $\rightarrow$ DSA Roadmap $\rightarrow$ Theory Guide $\rightarrow$ Problem Stream $\rightarrow$ Solution Reference Drawer $\rightarrow$ Analytics Dashboard.
- **Zero API Overhead**: Uses pre-formatted static demo responses with typing animations to prevent rate-limiting and latency.
- **Mobile Responsive**: Dynamically positions tour popover cards for both desktop and mobile screens (`window.innerWidth <= 768px`).

### 🔐 7. Dual Authentication & State Persistence
- **Supabase PostgreSQL Auth**: User account login/signup with session migration.
- **Instant Guest Mode**: Zero-friction instant access for guest users with local fallback persistence.
- **Page Reload State Persistence**: Preserves active tab, selected topic ID, subtab view, and active session across browser refreshes (F5).

---

## 🏗️ System Architecture & RAG Pipeline

```mermaid
flowchart TD
    subgraph Frontend ["React 18 + Vite 5 SPA (Frontend)"]
        UI[Chat Interface / DSA Roadmap / Dashboard]
        Tour[Interactive Onboarding Tour]
        RefPanel[Reference Solutions Drawer]
    end

    subgraph Backend ["FastAPI Python Backend (REST API)"]
        API[FastAPI Server (run.py / api/app.py)]
        Prep[Data Preprocessor & Chunk Builder]
        DB_Mgr[ChatDatabaseManager - Supabase Postgres]
    end

    subgraph RAG ["RAG Vector Engine"]
        Chroma[(ChromaDB Vector Store)]
        Embed[Embedding Manager - Gemini text-embedding-004]
        Retriever[LeetCodeRetriever]
        Generator[LeetCodeGenerator - Gemini 1.5 Pro / 2.0 Flash]
    end

    subgraph Storage ["Persistent Storage"]
        SupaDB[(Supabase PostgreSQL)]
        Local[(Browser LocalStorage / SessionStorage)]
    end

    UI <-->|HTTP REST / JSON| API
    API <--> DB_Mgr <--> SupaDB
    UI <--> Local
    API --> Retriever
    Retriever --> Embed
    Embed --> Chroma
    Chroma -->|Vector Match| Retriever
    Retriever --> Generator
    Generator -->|Synthesized Answer + References| API
```

### RAG Workflow Details:
1. **Data Ingestion & In-Memory Preprocessing**:
   - Company-wise CSV datasets (`data/cleaned_csvs/*.csv`) are parsed, cleaned, and converted into metadata-rich document chunks containing company name, problem title, frequency score, difficulty, and LeetCode problem URLs.
2. **Embedding & Vector Indexing**:
   - `EmbeddingManager` generates dense vector representations using Google Gemini's `text-embedding-004` model.
   - Vector embeddings and metadata chunks are indexed into **ChromaDB** (`vectorstore/chroma_db`).
3. **Metadata-Filtered Dense Retrieval**:
   - User queries (e.g., *"give me top 10 questions on dynamic programming for microsoft"*) are embedded and matched against ChromaDB using cosine similarity and metadata filters.
4. **Contextual Answer Synthesis**:
   - `LeetCodeGenerator` constructs an enriched prompt incorporating retrieved problem contexts, conversation history, and user constraints, returning markdown answers alongside structured reference cards.

---

## 🛠️ Technology Stack & Libraries

| Layer | Technologies Used |
| :--- | :--- |
| **Frontend Framework** | React 18, Vite 5 |
| **Styling & Icons** | Vanilla CSS (Dark Mode Glassmorphism), Modern Typography (Inter), Custom SVG Icon System |
| **Markdown & Math** | `react-markdown`, `remark-gfm`, `remark-math`, `rehype-katex` |
| **Syntax Highlighting** | `react-syntax-highlighter` (VS Code Dark Plus style) |
| **Backend Framework** | Python 3.10+, FastAPI, Uvicorn, Pydantic |
| **Vector Store** | ChromaDB (`chromadb`) |
| **Embeddings & LLM** | Google Gemini API (`google-generativeai`, `text-embedding-004`, `gemini-1.5-pro`) |
| **Database** | Supabase PostgreSQL (`supabase-py`), LocalStorage |
| **Deployment** | Render Static Site (Frontend SPA), Render Web Service (Backend API) |

---

## 📁 Repository Directory Layout

```
company-wise-dsa-rag/
├── README.md                           # Master Documentation
├── run.py                              # Main CLI & Backend Entrypoint
├── requirements.txt                    # Python Backend Dependencies
├── vercel.json                         # Vercel Deployment Headers & SPA Rewrites
├── configs/
│   └── config.py                       # Application Configurations & Env Keys
├── api/
│   ├── app.py                          # FastAPI Application & REST Endpoints
│   └── code_runner.py                  # Code Execution Runner Utility
├── rag/
│   ├── retriever.py                    # Metadata-Filtered Vector Retriever
│   └── generator.py                    # Gemini LLM Response Generator
├── embeddings/
│   └── embed_data.py                   # Embedding Manager (Gemini Embeddings)
├── vectorstore/
│   ├── chroma_manager.py               # ChromaDB Vector Store Controller
│   └── chat_db.py                      # Supabase Database Manager
├── preprocessing/
│   ├── clean_data.py                   # CSV Preprocessing & Normalization
│   └── metadata_builder.py             # Document Chunk & Metadata Builder
├── services/
│   ├── leetcode_sync.py                # LeetCode Profile GraphQL Sync Service
│   └── embedding_service.py            # Microservice Embedding API
├── data/
│   ├── cleaned_csvs/                   # Preprocessed Company-Wise Problem CSVs
│   └── strivers_a2z_sheet.json         # Strivers A2Z DSA Sheet Metadata & Problems
└── frontend_react/
    ├── index.html                      # HTML5 Entrypoint with Script Error Reload
    ├── package.json                    # React Dependencies & Vite Scripts
    ├── vite.config.js                  # Vite Configuration
    └── src/
        ├── main.jsx                    # React Root Entrypoint
        ├── App.jsx                     # Core State Manager & Layout Controller
        ├── index.css                   # Global Glassmorphic Design System & Media Queries
        ├── api/
        │   └── client.js               # API Client Service Layer
        ├── components/
        │   ├── AuthPortal.jsx          # Login, Signup & Guest Authentication Portal
        │   ├── Sidebar.jsx             # Dual-Tab Navigation (Chats & DSA Sheet)
        │   ├── ChatArea.jsx            # Main RAG Query & AI Chat View
        │   ├── DSALessonChat.jsx       # Topic Theory, Problem Stream & Solutions
        │   ├── LeetCodeDashboard.jsx   # Profile Stats, Metrics & Solved Log Pagination
        │   ├── ReferencePanel.jsx      # Right Sidebar Solutions & YouTube Drawer
        │   └── OnboardingTourModal.jsx # 9-Step Interactive Guided Onboarding Tour
        └── utils/
            └── leetcodeLinks.js        # Validated LeetCode URL Mapper & Fallbacks
```

---

## ⚡ Quickstart & Local Setup Guide

### 1. Prerequisites
- **Node.js**: v18.0.0 or higher
- **Python**: v3.10 or higher
- **Google Gemini API Key**: Obtain from [Google AI Studio](https://aistudio.google.com/)
- **Supabase Project Credentials** *(Optional for full account auth persistence)*

---

### 2. Backend Setup & Data Ingestion

1. **Clone the Repository**:
   ```bash
   git clone https://github.com/AgnivaSardar/Crack-My-DSA.git
   cd Crack-My-DSA
   ```

2. **Set Up Python Virtual Environment**:
   ```bash
   python -m venv venv
   # On Windows:
   .\venv\Scripts\activate
   # On macOS/Linux:
   source venv/bin/activate
   ```

3. **Install Dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

4. **Configure Environment Variables**:
   Create a `.env` file in the root directory:
   ```env
   GEMINI_API_KEY=your_gemini_api_key_here
   SUPABASE_URL=your_supabase_url_here
   SUPABASE_KEY=your_supabase_anon_key_here
   PORT=8000
   ```

5. **Run Data Ingestion Pipeline**:
   Clean dataset CSVs and build vector embeddings in ChromaDB:
   ```bash
   python run.py --ingest
   ```

6. **Start FastAPI Backend Server**:
   ```bash
   python run.py --api
   ```
   The backend API will be live at `http://localhost:8000`.

---

### 3. Frontend Setup (React + Vite)

1. **Navigate to Frontend Directory**:
   ```bash
   cd frontend_react
   ```

2. **Install Node Packages**:
   ```bash
   npm install
   ```

3. **Run Development Server**:
   ```bash
   npm run dev
   ```
   Open `http://localhost:5173` in your browser.

4. **Build Production Bundle**:
   ```bash
   npm run build
   ```

---

## 📡 API Endpoint Reference

### `POST /api/query`
Submits a query to the RAG pipeline and returns generated answers with retrieved LeetCode problem references.

**Request Body**:
```json
{
  "query": "give top questions for Google on Array",
  "history": [
    { "role": "user", "content": "Hello" },
    { "role": "assistant", "content": "Hi! How can I assist your DSA prep today?" }
  ],
  "limit": 10,
  "user_email": "user@example.com"
}
```

**Response**:
```json
{
  "answer": "### Top Google Questions on Array\n\n1. **Two Sum (LeetCode #1)**...",
  "retrieved_questions": [
    {
      "title": "Two Sum",
      "difficulty": "Easy",
      "frequency": 100.0,
      "company": "Google",
      "topics": "Array, Hash Table",
      "link": "https://leetcode.com/problems/two-sum/"
    }
  ]
}
```

### `GET /api/dsa/topics`
Retrieves all 16 Strivers A2Z DSA sheet topic modules with completed counts for a given user.

### `GET /api/dsa/problems/{topic_id}`
Fetches problems, theory guide, and solution code under a specific DSA topic sheet.

### `POST /api/leetcode/sync`
Syncs real-time statistics and solved problem logs for a LeetCode profile username.

---

## 🎨 UI/UX & Design Philosophy

- **Zero Unicode Emoji Rule**: All icons are clean, monochrome, scalable SVG components (`IconLock`, `IconConstruction`, `IconBack`, `IconCheck`, etc.) ensuring crisp rendering across all operating systems.
- **Glassmorphism & Vibrant Dark Theme**: Deep `#0a0a0c` dark mode aesthetics, HSL borders, dynamic glowing neon highlights (`#38bdf8`), and smooth micro-animations.
- **Mobile First & Responsive Layout**: Responsive drawer navigation, touch-friendly touch targets, and mobile viewport tour step positioning (`window.innerWidth <= 768px`).

---

## 📄 License & Acknowledgements

This project is licensed under the **MIT License**.

### Special Acknowledgements:
- **Striver (TakeUForward)** for the [Strivers A2Z DSA Sheet](https://takeuforward.org/strivers-a2z-dsa-course/strivers-a2z-dsa-course-sheet-2/).
- **LeetCode** for problem metrics and algorithmic challenges.
- **Google Gemini Team** for LLM and embedding APIs.
- **Supabase** for PostgreSQL database hosting.

---

<p center>
  Made with ❤️ by <a href="https://github.com/AgnivaSardar">Agniva Sardar</a>
</p>
