import os

from dotenv import load_dotenv
load_dotenv(override=True)

from abc import ABC, abstractmethod
from typing import Optional, List
import requests
from langchain_openai import ChatOpenAI
from langchain_core.embeddings import Embeddings
from langchain_core.language_models import BaseChatModel
from utils.config_handler import rag_conf
from utils.logger_handler import logger


# 最纯粹、已验证可用的千帆 Embedding 类

class QianfanEmbedding(Embeddings):
    # 千帆 bge-large-zh 单次请求文本数量上限（就是报错 max input length is 16）
    MAX_BATCH_SIZE = 16

    def __init__(self, api_key: str, model: str):
        if not api_key:
            raise ValueError("千帆 API Key 未设置，请在 .env 文件中配置 QIANFAN_API_KEY")
        self.api_key = api_key
        self.model = model
        self.url = "https://qianfan.baidubce.com/v2/embeddings"
        self.headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

    # ---------- 核心修复：分批 + 排序 ----------
    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        all_embeddings: list[list[float]] = []

        for i in range(0, len(texts), self.MAX_BATCH_SIZE):
            batch = texts[i : i + self.MAX_BATCH_SIZE]

            resp = requests.post(
                self.url,
                headers=self.headers,
                json={"model": self.model, "input": batch},
                timeout=60,
            )

            if resp.status_code != 200:
                logger.error(
                    f"千帆 Embedding 请求失败: {resp.status_code}, 返回信息: {resp.text}"
                )
            resp.raise_for_status()

            data = resp.json()["data"]

            # 接口返回的 index 是相对当前 batch 的，按它排序后拼回全局结果，
            # 保证 embeddings[k] 对应 texts[k]
            data.sort(key=lambda x: x["index"])
            all_embeddings.extend([item["embedding"] for item in data])

        return all_embeddings

    # ---------- 查询单条 ----------
    def embed_query(self, text: str) -> list[float]:
        resp = requests.post(
            self.url,
            headers=self.headers,
            json={"model": self.model, "input": [text]},
            timeout=60,
        )

        if resp.status_code != 200:
            logger.error(
                f"千帆 Embedding 请求失败: {resp.status_code}, 返回信息: {resp.text}"
            )
        resp.raise_for_status()

        return resp.json()["data"][0]["embedding"]

class BaseModelFactory(ABC):
    @abstractmethod
    def generator (self) -> Optional[Embeddings | BaseChatModel]:
        pass


class ChatModelFactory(BaseModelFactory):
    def generator (self) -> Optional[BaseChatModel]:
        api_key = os.getenv("DASHSCOPE_API_KEY")

        if not api_key:
            raise ValueError("阿里云 API Key 未设置，请在 .env 文件中配置 DASHSCOPE_API_KEY")

        return ChatOpenAI(
            model=rag_conf["chat_model_name"],
            api_key=api_key,
            base_url = "https://dashscope.aliyuncs.com/compatible-mode/v1"
        )


class EmbeddingsFactory(BaseModelFactory):
    def generator (self) -> Optional[Embeddings]:
        # 直接获取 Key，不需要 appid
        api_key = os.getenv("QIANFAN_API_KEY")

        return QianfanEmbedding(
            api_key=api_key,
            model=rag_conf["embedding_model_name"]  # 确保这里是 "bge-large-zh"
        )


# 实例化
chat_model = ChatModelFactory().generator()
embed_model = EmbeddingsFactory().generator()

# 测试代码
if __name__ == '__main__':
    print("--- 开始测试阿里云语言模型 ---")
    try:
        response = chat_model.invoke("你好，请回复我'阿里云连接成功'")
        print("阿里云回复:", response.content)
    except Exception as e:
        print("阿里云调用失败，错误信息:", str(e))

    print("\n--- 开始测试千帆嵌入模型 ---")
    try:
        embedding = embed_model.embed_query("测试文本")
        print(f"千帆连接成功，返回的向量维度是: {len(embedding)}")
    except Exception as e:
        print("千帆调用失败，错误信息:", str(e))