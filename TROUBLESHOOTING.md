# 开发排障笔记

记录本项目接入大模型 / 向量化服务时踩过的坑与解法，按「现象 → 根因 → 修复」整理。

## 1. 阿里云（DashScope）避坑指南
Key 与 Base URL 必须成套匹配：

按量付费 Key（sk-ws- 或 sk- 开头）必须配 https://dashscope.aliyuncs.com/compatible-mode/v1。

Coding Plan Key（sk-sp- 开头）必须配 https://coding.dashscope.aliyuncs.com/v1。

两者混用会导致 401 Incorrect API key 或 invalid access token。

环境变量优先级陷阱：

python-dotenv 默认不会覆盖系统已有的环境变量。如果系统/终端里残留了旧的错误 Key，哪怕你改了 .env 文件，代码依然会去读旧值。

解决方案：代码中必须写 load_dotenv(override=True)，并且在修改环境变量后，一定要重启 IDE 或终端，彻底清理缓存。

## 2. 百度千帆避坑指南
新版 API Key 格式与鉴权：

千帆新版 API Key（以 bce-v3/ALTAK- 开头）使用的是 Bearer Token 鉴权。早期的 LangChain 封装类（如 QianfanEmbeddingsEndpoint）要求 AK/SK，不兼容新版，因此需要手写 requests 请求。

不要乱传 appid：

千帆 v2 版本的 Embedding 接口中，appid 并非必须。如果没有在 API Key 的权限中绑定特定的 appid，乱传反而会触发 invalid_appId 错误。直接不传即可。

.env 文件格式洁净：

值两侧绝对不能有双引号 ""，也不能有首尾空格。python-dotenv 会把引号当作值的一部分读进去，导致发送给服务端的 Token 直接作废。

## 3. 通用排错思维（写给未来的自己）
最小化测试：当代码报 401 时，不要一直死磕代码。脱离框架，写一个最纯净的 requests.post 或 curl 脚本测试 Key。如果纯净脚本能通，就说明 100% 是框架代码或环境读取逻辑写错了。

日志大法：在读取 Key 后，临时 print(f"Key前缀: {api_key[:5]}, 长度: {len(api_key)}")。通过长度和前缀，能立刻发现是没读到 Key、读错了 Key，还是有多余的空格/引号。


## 4. 千帆 Embedding 批量请求超限与分块配置

现象：
调用 vector_store.add_documents() 时抛出 400 Client Error，控制台/日志报错：
`{"error":{"code":"invalid_argument","message":"embeddings max input length is 16","type":"invalid_request_error"}}`

根本原因：
1. 千帆的 Embedding 接口（如 bge-large-zh）有硬性限制：单次请求最多只能传入 16 条文本。
2. 原代码未做分批处理，直接一次性传入整个文件切片后的全部 list（往往远超 16 条）。
3. 附带隐患：如果切片（chunk_size）设置得过大，中文字符换算成 token 后，单条文本超过 512 token 也会导致 400 报错。

解决方案：

第一层防御：改造自定义的 QianfanEmbedding 类，实现自动分批。
必须在 embed_documents 方法中实现切片循环，并且**一定要根据返回结果的 index 排序**，否则存入 Chroma 的向量和文本会错位！
```python
def embed_documents(self, texts: list[str]) -> list[list[float]]:
    MAX_BATCH_SIZE = 16  # 千帆单次请求上限
    all_embeddings = []
    
    for i in range(0, len(texts), MAX_BATCH_SIZE):
        batch = texts[i : i + MAX_BATCH_SIZE]
        # ... 发送 requests.post 请求 ...
        data = resp.json()["data"]
        
        # 关键：接口返回的 index 是相对当前 batch 的，必须排序！
        data.sort(key=lambda x: x["index"])
        all_embeddings.extend([item["embedding"] for item in data])
        
    return all_embeddings
第二层防御：调整文本切片参数（治本）。
在 `config/chroma.yml` 中把 `chunk_size` 调小，避免单条超长。本项目当前配置：

chunk_size: 200 （字符）

chunk_overlap: 20

separators: ["\n\n", "\n", ".", "!", "?", "。", "！", "？", " ", ""]（优先按中文标点切）

经验总结：
在接入第三方大模型/向量化接口时，不要依赖底层框架（如 LangChain）的自动批处理机制，必须在自定义模型类（Factory/Embeddings）层面显式遵守官方的 QPS 和 Batch Size 限制。