# LexiGuard AI - Intelligent Legal RAG Platform

[![License](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.8+-blue.svg)](https://www.python.org/)
[![Node.js](https://img.shields.io/badge/node.js-16+-green.svg)](https://nodejs.org/)

LexiGuard AI is a sophisticated 3-Agent Retrieval-Augmented Generation (RAG) framework designed for comparative legal research, case analysis, and bias detection in judicial decisions. It operates entirely on a local vector database, ensuring privacy and eliminating LLM hallucinations, while leveraging advanced Semantic Search and Google Gemini for lawyer-grade insights.

## Table of Contents

- [Features](#features)
- [System Architecture & Data Flow](#system-architecture--data-flow)
- [Prerequisites](#prerequisites)
- [Installation](#installation)
- [Usage](#usage)
- [Ingesting New PDFs](#ingesting-new-pdfs)
- [API Documentation](#api-documentation)
- [Contributing](#contributing)
- [License](#license)
- [Troubleshooting](#troubleshooting)

## Features

- **Offline Operation**: Runs entirely on your local machine with no data sent to external servers.
- **Advanced RAG Pipeline**: 4-step ingestion and retrieval process for accurate legal document processing.
- **Bias Detection**: Analyzes judicial decisions for potential biases using AI-powered comparison.
- **Case Comparison**: Compare multiple legal cases side-by-side with structured summaries.
- **Semantic Search**: Utilizes state-of-the-art embeddings for precise document retrieval.
- **Full Document Viewer**: Direct access to original PDF files from search results.
- **Modern UI**: Responsive React frontend with intuitive navigation and visualization.

## System Architecture & Data Flow

Our system employs a highly optimized 4-step local pipeline:

### 1. Ingestion Pipeline & Vectorization
- **`extractor.py` & `cleaner.py`**: Extract text from PDFs using PyMuPDF/pdfplumber, cleaning whitespace, headers, and OCR artifacts.
- **`chunker.py` & `similarity_pipeline.py`**: Apply sliding window chunking (275 words per chunk, 55 overlap) to preserve legal context.
- **`embedder.py` & `chroma_client.py`**: Generate semantic vectors using `all-mpnet-base-v2` bi-encoder and store in local ChromaDB.

### 2. Search & Retrieval
- **`retriever.py`**: Performs hybrid semantic search against ChromaDB, retrieves relevant chunks, and resolves PDF locations from metadata.
- Frontend components (`LegalResultCard.jsx`, search interfaces) seamlessly integrate with retrieval results.

### 3. Agent Subsystems
- **Case Summarizer**: Generates structured lawyer-grade summaries from full document text.
- **Case Comparer & Bias Engine**: Analyzes pairs of cases for similarities, differences, and potential biases using injected document content.

### 4. Full Document Viewer
- Direct PDF serving via FastAPI endpoint for complete document access.

## Prerequisites

- **Python 3.8+**: For backend processing and AI models.
- **Node.js 16+**: For frontend development and build tools.
- **Virtual Environment**: Recommended for Python dependencies.
- **Legal PDFs**: Source documents for ingestion (PDF format).

## Installation

### Backend Setup

1. Navigate to the backend directory:
   ```bash
   cd backend
   ```

2. Create and activate a virtual environment:
   ```bash
   # Windows
   python -m venv venv
   venv\Scripts\activate

   # macOS/Linux
   python -m venv venv
   source venv/bin/activate
   ```

3. Install Python dependencies:
   ```bash
   pip install -r requirements.txt
   ```

### Frontend Setup

1. Navigate to the frontend directory:
   ```bash
   cd frontend
   ```

2. Install Node.js dependencies:
   ```bash
   npm install
   ```

## Usage

### Running the Application

1. **Start the Backend**:
   ```bash
   cd backend
   uvicorn app:app --reload --port 8000
   ```
   The backend will be available at `http://localhost:8000`.

2. **Start the Frontend** (in a new terminal):
   ```bash
   cd frontend
   npm run dev
   ```
   The frontend will be available at `http://localhost:5173`.

3. Open your browser and navigate to `http://localhost:5173` to access the LexiGuard interface.

### Key Features Usage

- **Search Cases**: Use the search box to query legal documents semantically.
- **View Summaries**: Click on case results to see AI-generated summaries.
- **Compare Cases**: Select multiple cases for side-by-side comparison and bias analysis.
- **View Full Documents**: Access original PDFs directly from search results.

## Ingesting New PDFs

To add new legal cases to your database:

1. Create a directory for your PDFs (e.g., `backend/docs/`).
2. Place your PDF files in this directory.
3. Run the ingestion script:
   ```bash
   cd backend
   python ingest.py --path ./docs
   ```

The system will process the PDFs, create embeddings, and store them in the local ChromaDB for immediate searching.

## API Documentation

The backend provides a REST API with the following key endpoints:

- `GET /api/query`: Search for cases
- `GET /api/document/summarize`: Generate case summaries
- `POST /api/compare`: Compare cases and detect biases
- `GET /api/document/serve`: Serve full PDF documents

For detailed API documentation, refer to the backend code or run the server and visit `http://localhost:8000/docs` for interactive Swagger documentation.

## Contributing

We welcome contributions! Please follow these steps:

1. Fork the repository.
2. Create a feature branch: `git checkout -b feature-name`.
3. Make your changes and commit: `git commit -m 'Add feature'`.
4. Push to the branch: `git push origin feature-name`.
5. Submit a pull request.

Please ensure your code follows the project's style guidelines and includes appropriate tests.

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## Troubleshooting

### Common Issues

- **Backend won't start**: Ensure all Python dependencies are installed and virtual environment is activated.
- **Frontend build fails**: Check Node.js version and run `npm install` again.
- **Search returns no results**: Verify PDFs have been ingested and ChromaDB is populated.
- **PDF viewing issues**: Ensure PDF files are accessible and paths are correct in metadata.

### Getting Help

If you encounter issues not covered here, please check the [SETUP_GUIDE.md](SETUP_GUIDE.md) or open an issue on the repository.

---

*LexiGuard AI empowers legal professionals with AI-driven insights while maintaining complete data privacy and control.*

---
