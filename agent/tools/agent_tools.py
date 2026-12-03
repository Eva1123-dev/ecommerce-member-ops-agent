import csv
import os

from langchain_core.tools import tool
from rag.rag_service import RagSummarizeService
from utils import config_handler
from utils.logger_handler import logger
from utils.path_tool import get_abs_path

rag = RagSummarizeService()

# 演示用 mock 数据：确定性，保证多次生成的结果一致
# 接真实系统时，改成从登录态 / 业务接口 / 数据仓库读取
LOGISTICS_MOCK = {
    "深圳": "城市深圳：本地仓覆盖，标准配送次日达（平均18小时），数码3C与个护当日截单前下单可次日达；大促期间顺延1-2天",
    "杭州": "城市杭州：华东仓覆盖，标准配送次日达（平均22小时），家居大件支持预约配送时段；大促期间顺延1-2天",
    "成都": "城市成都：西南仓覆盖，标准配送2日达（平均42小时），生鲜冷链单独计费；大促期间顺延1-2天",
}

external_data = {}


def _demo_conf() -> dict:
    return config_handler.get_agent_conf()


@tool(description="从会员知识库检索会员权益、售后退换、订单物流、优惠券活动与品类选购资料")
def rag_summarize(query: str) -> str:
    return rag.rag_summarize(query)


@tool(description="获取指定城市的配送时效与仓配能力，以消息字符串形式返回")
def get_logistics_eta(city: str) -> str:
    return LOGISTICS_MOCK.get(
        city,
        f"城市{city}：由异地仓发货，标准配送2-4日，偏远地区5-7日；大促期间整体顺延1-2天",
    )


@tool(description="获取当前会员所在城市，以纯字符串形式返回")
def get_member_city() -> str:
    return str(_demo_conf().get("demo_city", "深圳"))


@tool(description="获取当前会员的唯一标识（会员ID），以纯字符串形式返回")
def get_member_id() -> str:
    return str(_demo_conf().get("demo_member_id", "M1001"))


@tool(description="获取当前月份，格式 YYYY-MM，以纯字符串形式返回")
def get_current_month() -> str:
    return str(_demo_conf().get("demo_month", "2025-12"))


def generate_external_data():
    """
    把 data/external/records.csv 载入内存，结构：
    {
        "M1001": {
            "2025-01": {"会员画像": "...", "消费概览": "...", "售后与权益": "...", "同类对比": "..."},
            ...
        },
        ...
    }
    """
    if external_data:
        return

    # 运行时取配置：不直接下标，避免配置为空时出现 'NoneType' object is not subscriptable
    conf = config_handler.get_agent_conf()
    external_data_path = get_abs_path(
        conf.get("external_data_path", "data/external/records.csv")
    )

    if not os.path.exists(external_data_path):
        raise FileNotFoundError(f"会员消费记录文件{external_data_path}不存在")

    with open(external_data_path, "r", encoding="utf-8", newline="") as f:
        rows = list(csv.reader(f))

    for arr in rows[1:]:                       # 跳过表头
        if len(arr) < 6:
            continue

        # csv 模块已处理引号；再把数据里的字面量 \n 还原成换行，报告更易读
        member_id, profile, spending, after_sales, benchmark, month = [
            x.strip().replace("\\n", "\n") for x in arr[:6]
        ]

        external_data.setdefault(member_id, {})[month] = {
            "会员画像": profile,
            "消费概览": spending,
            "售后与权益": after_sales,
            "同类对比": benchmark,
        }


@tool(description="从业务系统获取指定会员在指定月份的月度消费记录，以纯字符串形式返回；未检索到返回空字符串")
def fetch_external_data(member_id: str, month: str) -> str:
    generate_external_data()

    member_id, month = str(member_id).strip(), str(month).strip()
    record = external_data.get(member_id, {}).get(month)

    if not record:
        logger.warning(f"[fetch_external_data]未检索到会员 {member_id} 在 {month} 的消费记录")
        return ""

    # 声明的是 -> str，就返回字符串，不要返回 dict
    return "\n".join(f"{k}：{v}" for k, v in record.items())


@tool(description="无入参，调用后触发中间件为报告生成场景动态注入上下文，供后续提示词切换使用")
def fill_context_for_report():
    return "fill_context_for_report已调用"
