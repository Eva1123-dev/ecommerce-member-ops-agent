"""
yaml 配置加载：
    k: v
"""
import yaml
from utils.path_tool import get_abs_path


def _load_yaml(config_path: str, encoding: str = "utf-8") -> dict:
    """统一读取 yaml。空文件/格式错误直接报错，避免出现 agent_conf = None 这类隐性错误。"""
    with open(config_path, "r", encoding=encoding) as f:
        data = yaml.safe_load(f)

    if data is None:
        raise ValueError(f"配置文件为空：{config_path}，请至少写入一组 key: value")
    if not isinstance(data, dict):
        raise TypeError(f"配置文件内容应为 key: value 格式：{config_path}，实际为 {type(data).__name__}")

    return data


def load_rag_config(config_path: str = None, encoding: str = "utf-8"):
    return _load_yaml(config_path or get_abs_path("config/rag.yml"), encoding)


def load_chroma_config(config_path: str = None, encoding: str = "utf-8"):
    return _load_yaml(config_path or get_abs_path("config/chroma.yml"), encoding)


def load_prompts_config(config_path: str = None, encoding: str = "utf-8"):
    return _load_yaml(config_path or get_abs_path("config/prompts.yml"), encoding)


def load_agent_config(config_path: str = None, encoding: str = "utf-8"):
    return _load_yaml(config_path or get_abs_path("config/agent.yml"), encoding)


rag_conf = load_rag_config()
chroma_conf = load_chroma_config()
prompts_conf = load_prompts_config()
agent_conf = load_agent_config()


def get_agent_conf() -> dict:
    """运行时取配置。

    Streamlit 的脚本重跑不会重新执行已 import 的模块（sys.modules 缓存），
    启动时若 agent.yml 为空，模块级 agent_conf 会一直是 None。
    这里在值为空时重新读盘，保证改完配置后无需重启也能生效。
    """
    global agent_conf
    if not agent_conf:
        agent_conf = load_agent_config()
    return agent_conf


if __name__ == '__main__':
    print(rag_conf["chat_model_name"])
