from langchain_groq import ChatGroq
from dotenv import load_dotenv
load_dotenv()

from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_core.runnables import RunnablePassthrough,RunnableLambda

import os

def get_llm():
    return ChatGroq(model="openai/gpt-oss-120b",temperature=0,groq_api_key=os.getenv("GROQ_API_KEY"))


def spilt_chunks(transcript:str)->list:
    splitter=RecursiveCharacterTextSplitter(
        chunk_size=3000,
        chunk_overlap=200
    )
    return splitter.split_text(transcript)

def summarizer(transcript:str)->str:
    llm=get_llm()

    prompt=ChatPromptTemplate.from_messages([
       
        ("system","Summarize this portion of text concisely"),
        ("human","{text}")
    ])

    chain=prompt |  llm | StrOutputParser()

    chunks=spilt_chunks(transcript)
    chunk_summary= [chain.invoke({"text":chunk}) for chunk in chunks]

     #to combine all the summary of each chunk 
    combined_chunk="\n\n".join(chunk_summary)

    combined_prompt = ChatPromptTemplate.from_messages(
        [
        (
            "system",
            "You are an expert meeting summarizer. Combine these partial summaries "
            "into one final professional meeting summary in bullet points.",
        ),
        ("human", "{text}"),
    ]
    )

    final_chain= (
        RunnablePassthrough() | RunnableLambda(lambda x:{"text":x}) | combined_prompt | llm | StrOutputParser()
    )

    return final_chain.invoke(combined_chunk)

def generate_title(transcript:str)->str:
    llm=get_llm()

    title_prompt=ChatPromptTemplate.from_messages([
             (
                "system",
                "Based on the meeting transcript, generate a short professional meeting title "
                "(max 8 words). Only return the title, nothing else.",
            ),
            ("human", "{text}"),
        ])

    title_chain= RunnablePassthrough() | RunnableLambda(lambda x:{"text":x}) | title_prompt |llm|StrOutputParser()


    return title_chain.invoke(transcript[:2000])