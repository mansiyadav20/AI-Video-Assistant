import os
from langchain_community.vectorstores import Chroma
from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_core.documents import Document

CHROMA_DIR = "vector_db"
COLLECTION_NAME="transcripts"
EMBEDDING_MODEL="all-MiniLM-L6-v2"

def get_embedding():
    return HuggingFaceEmbeddings(model_name=EMBEDDING_MODEL)

def build_vector_store(transcript:str)->Chroma:
    print("Building vector store...")

    splitter=RecursiveCharacterTextSplitter(chunk_size=500, chunk_overlap=100)
    chunks=splitter.split_text(transcript)

    docs=[
        Document(page_content=chunk,metadata={"chunk_index":i})   #prints page content and metadata for all chunks
        for i,chunk in enumerate(chunks)
    ]

    embedding=get_embedding()
    vector_store=Chroma.from_documents(
        documents=docs,
        embedding=embedding,
        collection_name=COLLECTION_NAME,
        persist_directory=CHROMA_DIR
    )

    return vector_store

#to get from the store
def load_vector_store()->Chroma:
    embedding=get_embedding()
    vector_store=Chroma(
        embedding_function=embedding,
        collection_name=COLLECTION_NAME,
        persist_directory=CHROMA_DIR
    )

    return vector_store

#the retriver retrive from the vector store
def get_retriver(vector_store:Chroma,k:int=4):  #it will rteurn perform similarity search and return the top k most similar documents
    retriever=vector_store.as_retriever(search_type="similarity",search_kwargs={"k":k})
    return retriever
   