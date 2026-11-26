# -*- coding: utf-8 -*-
"""多方案浏览：阶段4 — 与面板通信（PushState 推方案/参数/收藏绑定；plan_* 命令）"""
M = r'D:\AIbrower\MediaEyeBrowser\main.cpp'


def rep(old, new, tag):
    s = open(M, encoding='utf-8', errors='replace').read()
    n = s.count(old)
    assert n == 1, '%s: 锚点命中 %d 次' % (tag, n)
    open(M, 'w', encoding='utf-8', newline='').write(s.replace(old, new, 1))
    print('ok:', tag)


# 1) 收藏推送带 planId
rep('''        o.set("isFolder", Json::makeBool(b.isFolder));
        o.set("sort", Json::makeNum(b.sort));''',
'''        o.set("isFolder", Json::makeBool(b.isFolder));
        o.set("sort", Json::makeNum(b.sort));
        o.set("planId", Json::makeNum(b.planId));   // 专属浏览方案（0=跟随默认）''', '收藏推送带 planId')

# 2) 浏览参数推送补齐（全部可调项）+ 生效方案
rep('''    bpj.set("store", Json::makeBool(C.storePosts));
    st.set("bp", bpj);''',
'''    bpj.set("store", Json::makeBool(C.bp.store || C.storePosts));
    bpj.set("dwellMax", Json::makeNum(C.bp.dwellMax));
    bpj.set("scrollMin", Json::makeNum(C.bp.scrollMin));
    bpj.set("scrollMax", Json::makeNum(C.bp.scrollMax));
    bpj.set("scrollSmooth", Json::makeBool(C.bp.scrollSmooth));
    bpj.set("backMin", Json::makeNum(C.bp.backMin));
    bpj.set("backMax", Json::makeNum(C.bp.backMax));
    bpj.set("backPct", Json::makeNum(C.bp.backPct));
    bpj.set("clickPct", Json::makeNum(C.bp.clickPct));
    bpj.set("topPct", Json::makeNum(C.bp.topPct));
    bpj.set("deepMin", Json::makeNum(C.bp.deepMin));
    bpj.set("deepMax", Json::makeNum(C.bp.deepMax));
    bpj.set("mouseSpeed", Json::makeNum(C.bp.mouseSpeed));
    bpj.set("keyPct", Json::makeNum(C.bp.keyPct));
    bpj.set("extractSec", Json::makeNum(C.bp.extractSec));
    bpj.set("planId", Json::makeNum(C.activePlanId));
    bpj.set("planName", Json::makeStr(C.activePlanName));
    st.set("bp", bpj);
    // 方案列表（含全部参数，面板编辑器直接回填）
    Json plans = Json::makeArr();
    for (auto& pl : C.plans) {
        Json o = Json::makeObj();
        o.set("id", Json::makeNum(pl.id));
        o.set("name", Json::makeStr(pl.name));
        o.set("site", Json::makeStr(pl.site));
        o.set("builtin", Json::makeBool(pl.builtin));
        o.set("isDefault", Json::makeBool(pl.isDefault));
        const auto& p = pl.p;
        o.set("anthropo", Json::makeBool(p.anthropo));
        o.set("speed", Json::makeNum(p.speed));
        o.set("clickLinks", Json::makeBool(p.clickLinks));
        o.set("mouseMove", Json::makeBool(p.mouseMove));
        o.set("maxMin", Json::makeNum(p.maxMin));
        o.set("readSec", Json::makeNum(p.readSec));
        o.set("dwellMax", Json::makeNum(p.dwellMax));
        o.set("scrollMin", Json::makeNum(p.scrollMin));
        o.set("scrollMax", Json::makeNum(p.scrollMax));
        o.set("scrollSmooth", Json::makeBool(p.scrollSmooth));
        o.set("backMin", Json::makeNum(p.backMin));
        o.set("backMax", Json::makeNum(p.backMax));
        o.set("backPct", Json::makeNum(p.backPct));
        o.set("clickPct", Json::makeNum(p.clickPct));
        o.set("topPct", Json::makeNum(p.topPct));
        o.set("deepMin", Json::makeNum(p.deepMin));
        o.set("deepMax", Json::makeNum(p.deepMax));
        o.set("mouseSpeed", Json::makeNum(p.mouseSpeed));
        o.set("keyPct", Json::makeNum(p.keyPct));
        o.set("extractSec", Json::makeNum(p.extractSec));
        o.set("store", Json::makeBool(p.store));
        plans.push(o);
    }
    st.set("plans", plans);''', '推送方案与完整参数')

# 3) 方案命令
rep('''    } else if (cmd == "clear_data") {''',
'''    } else if (cmd == "plan_save" || cmd == "plan_new" || cmd == "plan_del" ||
               cmd == "plan_default" || cmd == "plan_assign" || cmd == "plan_apply") {
        auto has = [&](const char* k) { return !P(k).empty(); };
        auto setI = [&](const char* k, int& dst, int lo, int hi) {
            if (!has(k)) return;
            int v = PN(k);
            dst = v < lo ? lo : (v > hi ? hi : v);
        };
        auto setB = [&](const char* k, bool& dst) { if (has(k)) dst = P(k) == "1"; };
        std::string msg;
        bool ok = true;

        if (cmd == "plan_save") {
            AppCore::BrowsePlan pl;
            pl.id = PN("id");
            pl.name = P("name");
            if (pl.name.empty()) pl.name = "未命名方案";
            pl.site = P("site");
            if (pl.id > 0) {                       // 编辑：保留 builtin/default 标记
                for (auto& p : C.plans) if (p.id == pl.id) { pl.builtin = p.builtin; pl.isDefault = p.isDefault; }
            }
            auto& p = pl.p;
            setB("anthropo", p.anthropo);
            setI("speed", p.speed, 0, 2);
            setB("clickLinks", p.clickLinks);
            setB("mouseMove", p.mouseMove);
            setI("maxMin", p.maxMin, 1, 120);
            setI("readSec", p.readSec, 1, 30);
            setI("dwellMax", p.dwellMax, 0, 15);
            setI("scrollMin", p.scrollMin, 10, 100);
            setI("scrollMax", p.scrollMax, 10, 100);
            setB("scrollSmooth", p.scrollSmooth);
            setI("backMin", p.backMin, 1, 45);
            setI("backMax", p.backMax, 1, 45);
            setI("backPct", p.backPct, 0, 45);
            setI("clickPct", p.clickPct, 0, 60);
            setI("topPct", p.topPct, 0, 30);
            setI("deepMin", p.deepMin, 3, 120);
            setI("deepMax", p.deepMax, 3, 120);
            setI("mouseSpeed", p.mouseSpeed, 1, 10);
            setI("keyPct", p.keyPct, 0, 100);
            setI("extractSec", p.extractSec, 2, 60);
            setB("store", p.store);
            if (p.scrollMax < p.scrollMin) p.scrollMax = p.scrollMin;
            if (p.backMax < p.backMin) p.backMax = p.backMin;
            if (p.deepMax < p.deepMin) p.deepMax = p.deepMin;
            int nid = C.savePlan(pl);
            ok = nid > 0;
            msg = ok ? ("方案已保存：" + pl.name) : "方案保存失败（名称不能为空）";
            if (ok) {
                C.loadPlans();
                for (auto& q : C.plans) if (q.id == C.activePlanId) C.bp = q.p;   // 同步生效参数
            }
        } else if (cmd == "plan_new") {
            int from = PN("from");
            AppCore::BrowsePlan pl;
            pl.name = P("name").empty() ? "新方案" : P("name");
            bool got = false;
            for (auto& p : C.plans) if (p.id == from) { pl.p = p.p; pl.site = p.site; got = true; }
            if (!got) { if (const AppCore::BrowsePlan* dp = C.defaultPlan()) pl.p = dp->p; }
            int nid = C.savePlan(pl);
            ok = nid > 0;
            msg = ok ? ("已新建方案：" + pl.name) : "新建方案失败";
            if (ok) C.loadPlans();
        } else if (cmd == "plan_del") {
            int id = PN("id");
            ok = C.delPlan(id);
            msg = ok ? "方案已删除" : "内置/默认方案不可删除（先改默认）";
            if (ok) C.loadPlans();
        } else if (cmd == "plan_default") {
            int id = PN("id");
            ok = C.setDefaultPlan(id);
            C.loadPlans();
            msg = ok ? "已设为默认方案" : "设置默认方案失败";
        } else if (cmd == "plan_assign") {
            int bmId = PN("bmId"), planId = PN("planId");
            ok = C.assignPlan(bmId, planId);
            msg = ok ? "已为该网站绑定专属方案" : "绑定失败";
        } else if (cmd == "plan_apply") {           // 立即应用（预演/切换当前参数）
            int id = PN("id");
            ok = false;
            for (auto& p : C.plans) {
                if (p.id != id) continue;
                C.bp = p.p;
                C.activePlanId = p.id;
                C.activePlanName = p.name;
                C.storePosts = p.p.store;
                ok = true;
            }
            msg = ok ? ("已应用方案：" + C.activePlanName) : "方案不存在";
        }
        Json st = Json::makeObj();
        st.set("msg", Json::makeStr(msg));
        SendPanel("browse", st);
        PushState();
    } else if (cmd == "clear_data") {''', 'plan_* 命令')

print('阶段4 通信层完成')
