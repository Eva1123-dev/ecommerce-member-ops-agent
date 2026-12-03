-- 会员消费数据 SQL 查询集（对应月度经营报告的分析口径）
-- 前置：先执行 python sql/build_db.py 生成 data/external/shop.db
-- 运行：python sql/run_queries.py，或用 PyCharm Database 工具窗打开 shop.db 逐条执行
--
-- 设计说明：records.csv 原本是一张拼好字符串的宽表，导入时拆成
--   members（维表：城市/等级等维度）+ monthly_records（事实表：每月数值指标）
-- ①②⑤ 需要 JOIN 维表，③④ 是窗口函数，共同覆盖「多表关联 + 窗口函数」。


-- ① 每月 GMV 前 3 的会员（JOIN 维表带出城市与等级）
--    用途：月度报告的「重点会员」圈选
SELECT m.month,
       r.member_id,
       mem.city,
       mem.member_level,
       r.gmv
FROM monthly_records r
JOIN members mem ON mem.member_id = r.member_id
JOIN (
    SELECT month,
           member_id,
           RANK() OVER (PARTITION BY month ORDER BY gmv DESC) AS rk
    FROM monthly_records
) m ON m.month = r.month AND m.member_id = r.member_id
WHERE m.rk <= 3
ORDER BY m.month, m.rk;


-- ② 每个会员各月的 GMV 排名（窗口函数：RANK）
--    用途：观察会员月度消费在全会员中的位置变化
SELECT member_id,
       month,
       gmv,
       RANK() OVER (PARTITION BY month ORDER BY gmv DESC) AS gmv_rank
FROM monthly_records
ORDER BY month, gmv_rank
LIMIT 20;


-- ③ 每个会员本月 vs 上月的 GMV 环比（窗口函数：LAG）
--    用途：月度报告的「消费表现」环比解读；环比下降超 30% 记为明显下滑
SELECT member_id,
       month,
       gmv,
       LAG(gmv) OVER (PARTITION BY member_id ORDER BY month)   AS prev_gmv,
       ROUND(
           (gmv - LAG(gmv) OVER (PARTITION BY member_id ORDER BY month))
           / LAG(gmv) OVER (PARTITION BY member_id ORDER BY month) * 100, 1
       )                                                       AS mom_change_pct
FROM monthly_records
ORDER BY member_id, month;


-- ④ 每个会员年内累计消费（窗口函数：SUM OVER 滚动累计）
--    用途：对应演示数据里「累计积分/累计消费」的口径
SELECT member_id,
       month,
       gmv,
       SUM(gmv) OVER (PARTITION BY member_id ORDER BY month) AS gmv_running_total
FROM monthly_records
ORDER BY member_id, month;


-- ⑤ 每个会员复购率与其同层级（会员等级）平均值的对比（JOIN + AVG OVER）
--    用途：报告「同层级对比」一节的 SQL 版——判断该会员是高于还是低于同层级均值
SELECT r.member_id,
       mem.member_level,
       r.month,
       r.repurchase_rate,
       ROUND(AVG(r.repurchase_rate) OVER (PARTITION BY mem.member_level, r.month), 1) AS level_avg_rate,
       ROUND(r.repurchase_rate
             - AVG(r.repurchase_rate) OVER (PARTITION BY mem.member_level, r.month), 1) AS diff_vs_level
FROM monthly_records r
JOIN members mem ON mem.member_id = r.member_id
WHERE r.member_id IN ('M1001', 'M1005', 'M1010')   -- 三名 PLUS 会员做演示
ORDER BY r.member_id, r.month;
