"""采集成功率验收门禁（阶段二）

用法：
    python tests/factory/ingest_gate.py            # 默认：net/sniff 通道 ≥95%
    python tests/factory/ingest_gate.py --rate 90  # 自定义门槛
    python tests/factory/ingest_gate.py --days 3   # 看最近 N 天（默认仅今天）

判定口径（与面板一致）：
    覆盖率 = (seen - rejected) / seen   （平台给出的条目里，有多少被我们拿到）
        stored = 首次入库；dupe = 已在库（滚动/刷新重复命中，不算失败）；rejected = 真失败
    seen 必须闭合：seen == stored + dupe + rejected（不闭合=有"无声缺口"，直接判失败）

退出码：0 = 全部达标；1 = 有平台低于门槛或有缺口。
"""
import argparse, os, sqlite3, sys, datetime

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # 项目根（tests/factory/ → 上两级）
DB = os.path.join(ROOT, 'mediaeye.db')
PLAT_ZH = {'douyin': '抖音', 'kuaishou': '快手', 'bilibili': 'B站', 'xiaohongshu': '小红书',
           'weibo': '微博', 'zhihu': '知乎', 'toutiao': '头条', 'tieba': '百度贴吧', 'baidu': '百度',
           'generic': '通用'}
MAIN_SOURCES = ('net', 'sniff')          # 主通道（DOM 是兜底，不参与门槛）


def load(days):
    if not os.path.exists(DB):
        print('[FAIL] 找不到数据库: %s' % DB)
        sys.exit(1)
    con = sqlite3.connect('file:%s?mode=ro' % DB, uri=True)
    if days <= 1:
        since = datetime.date.today().isoformat()
        where = 'WHERE day = ?'
        args = (since,)
    else:
        since = (datetime.date.today() - datetime.timedelta(days=days - 1)).isoformat()
        where, args = 'WHERE day >= ?', (since,)
    rows = con.execute(
        'SELECT platform, source, SUM(seen), SUM(stored), SUM(rejected), SUM(dupe) '
        'FROM ingest_stats %s GROUP BY platform, source ORDER BY platform, source' % where,
        args).fetchall()
    con.close()
    return rows, since


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--rate', type=float, default=95.0, help='主通道成功率门槛，默认 95')
    ap.add_argument('--days', type=int, default=1, help='统计最近 N 天（默认仅今天）')
    ap.add_argument('--min-seen', type=int, default=5, help='样本下限：seen 小于该值不判定，避免 1/1 的假达标')
    a = ap.parse_args()

    rows, since = load(a.days)
    if not rows:
        print('[FAIL] 自 %s 起没有任何采集统计（确认程序在跑、采集开关 stream_enabled=1）' % since)
        sys.exit(1)

    print('===== 采集覆盖率门禁（门槛 %.1f%%，样本 seen≥%d，自 %s）=====' % (a.rate, a.min_seen, since))
    print('%-10s %-6s %6s %7s %6s %6s %8s  %s' % ('平台', '通道', 'seen', 'stored', 'dupe', 'rej', '覆盖率', '判定'))
    bad = 0
    checked = 0
    for plat, src, seen, stored, rej, dupe in rows:
        seen, stored, rej, dupe = seen or 0, stored or 0, rej or 0, dupe or 0
        rate = ((seen - rej) * 100.0 / seen) if seen else 0.0   # 覆盖率：dupe 不算失败
        gap = seen - stored - dupe - rej
        marks = []
        if gap != 0:
            marks.append('缺口%d(未归因)' % gap)
        verdict = '—'
        if src in MAIN_SOURCES:
            checked += 1
            if seen < a.min_seen:
                marks.append('样本不足')
                verdict = 'SKIP'
            elif rate < a.rate:
                marks.append('低于门槛')
                verdict = 'FAIL'
                bad += 1
            else:
                verdict = 'PASS'
        print('%-10s %-6s %6d %7d %6d %6d %7.1f%%  %-4s %s'
              % (PLAT_ZH.get(plat, plat), src, seen, stored, dupe, rej, rate, verdict, '；'.join(marks)))
        if gap != 0 and src in MAIN_SOURCES:
            bad += 1

    print('\n主通道被判定通道数: %d' % checked)
    if bad:
        print('RESULT: FAIL（%d 项问题）— 需要按通道归因治理' % bad)
        return 1
    print('RESULT: PASS（全部主通道达标且口径闭合）')
    return 0


if __name__ == '__main__':
    sys.exit(main())
