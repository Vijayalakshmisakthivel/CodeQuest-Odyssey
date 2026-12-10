from pathlib import Path
import pickle
import os

import chromadb
from sklearn.feature_extraction.text import TfidfVectorizer

from curriculum_c import LEVELS

# RAG storage path for local and cloud deployment
DEFAULT_DATA_DIR = (
    r"D:\CodeQuest-RAG-Data"
    if os.name == "nt"
    else "/tmp/codequest-rag-data"
)

DATA_DIR = Path(os.getenv("RAG_DATA_DIR", DEFAULT_DATA_DIR))

DB_PATH = str(DATA_DIR / "chroma_db")
VECTORIZER_PATH = DATA_DIR / "tfidf_vectorizer.pkl"

DATA_DIR.mkdir(parents=True, exist_ok=True)

Path(DB_PATH).mkdir(parents=True, exist_ok=True)

COLLECTION_NAME = "codequest_c_curriculum_tfidf"


def get_collection():
    """Connect to ChromaDB without its default ONNX embedding."""

    client = chromadb.PersistentClient(path=DB_PATH)

    collection = client.get_or_create_collection(
        name=COLLECTION_NAME,
        embedding_function=None,
        metadata={"description": "CodeQuest C curriculum using TF-IDF"},
    )

    return collection


def build_documents():
    """Convert all curriculum levels into searchable documents."""

    documents = []
    ids = []
    metadatas = []

    for level in LEVELS:
        number = level.get("level_number", 0)

        content = f"""
        Level: {number}
        Title: {level.get('title', '')}
        Topic: {level.get('topic', '')}
        Concept: {level.get('concept_explanation', '')}
        Real World Example: {level.get('real_world_example', '')}
        Lesson Code: {level.get('lesson_code_example', '')}
        Mission: {level.get('mission', '')}
        """

        documents.append(content)
        ids.append(f"c_level_{number}")

        metadatas.append({
            "level_number": int(number),
            "title": str(level.get("title", "")),
            "topic": str(level.get("topic", "")),
        })

    return documents, ids, metadatas


def index_curriculum():
    """Create local TF-IDF vectors and store them in ChromaDB."""

    documents, ids, metadatas = build_documents()

    vectorizer = TfidfVectorizer(
        stop_words="english",
        ngram_range=(1, 2),
    )

    vectors = vectorizer.fit_transform(documents).toarray()

    with open(VECTORIZER_PATH, "wb") as file:
        pickle.dump(vectorizer, file)

    collection = get_collection()

    collection.upsert(
        ids=ids,
        documents=documents,
        metadatas=metadatas,
        embeddings=vectors.tolist(),
    )

    return collection.count()


def search_curriculum(question, n_results=3):
    """Search for relevant C programming curriculum information."""

    if not VECTORIZER_PATH.exists():
        index_curriculum()

    with open(VECTORIZER_PATH, "rb") as file:
        vectorizer = pickle.load(file)

    collection = get_collection()

    query_vector = vectorizer.transform([question]).toarray()

    results = collection.query(
        query_embeddings=query_vector.tolist(),
        n_results=min(n_results, collection.count()),
    )

    return results


if __name__ == "__main__":
    print("Indexing CodeQuest C Programming Curriculum...")

    total = index_curriculum()

    print(f"Successfully indexed {total} curriculum levels!")

    question = "What are variables and data types in C?"

    print("\nTesting local RAG search...")

    results = search_curriculum(question)

    for document in results["documents"][0]:
        print("\n------------------------------")
        print(document)

    print("\nLocal RAG test completed!")