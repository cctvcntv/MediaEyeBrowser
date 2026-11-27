import io
p = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
s = io.open(p, encoding='utf-8', newline='').read()

def rep(a, b, tag, cnt=1):
    global s
    if s.count(a) != cnt:
        print('[FAIL]', tag, s.count(a))
        return False
    s = s.replace(a, b, cnt)
    print('[ok]', tag)
    return True

# ① 实时信息列表：去掉「链接」列（全是 https://… 截断，无信息价值）+ 去掉网格线 + 行高 24
rep('''        SendMessageW(g_streamList, LVM_SETEXTENDEDLISTVIEWSTYLE, 0,
                     LVS_EX_FULLROWSELECT | LVS_EX_GRIDLINES | LVS_EX_DOUBLEBUFFER);
        LVCOLUMNW col;
        col.mask = LVCF_TEXT | LVCF_WIDTH;
        col.cx = D(56); col.pszText = (LPWSTR)L"平台";
        SendMessageW(g_streamList, LVM_INSERTCOLUMNW, 0, (LPARAM)&col);
        col.cx = D(172); col.pszText = (LPWSTR)L"标题";
        SendMessageW(g_streamList, LVM_INSERTCOLUMNW, 1, (LPARAM)&col);
        col.cx = D(64); col.pszText = (LPWSTR)L"链接";
        SendMessageW(g_streamList, LVM_INSERTCOLUMNW, 2, (LPARAM)&col);''',
'''        SendMessageW(g_streamList, LVM_SETEXTENDEDLISTVIEWSTYLE, 0,
                     LVS_EX_FULLROWSELECT | LVS_EX_DOUBLEBUFFER);
        {   // 行高（ImageList 撑高，Chrome 密度）
            HIMAGELIST il = ImageList_Create(1, D(24), ILC_COLOR32, 1, 1);
            SendMessageW(g_streamList, LVM_SETIMAGELIST, LVSIL_SMALL, (LPARAM)il);
        }
        LVCOLUMNW col;
        col.mask = LVCF_TEXT | LVCF_WIDTH;
        col.cx = D(64); col.pszText = (LPWSTR)L"平台";
        SendMessageW(g_streamList, LVM_INSERTCOLUMNW, 0, (LPARAM)&col);
        col.cx = D(224); col.pszText = (LPWSTR)L"标题";      // 宽度让给标题，链接改由悬浮提示看
        SendMessageW(g_streamList, LVM_INSERTCOLUMNW, 1, (LPARAM)&col);''',
    '实时信息列表：去链接列 + 去网格 + 行高 24')

# ② 预警列表同样处理
rep('''        SendMessageW(g_alertList, LVM_SETEXTENDEDLISTVIEWSTYLE, 0,
                     LVS_EX_FULLROWSELECT | LVS_EX_GRIDLINES | LVS_EX_DOUBLEBUFFER);
        col.mask = LVCF_TEXT | LVCF_WIDTH;
        col.cx = D(56); col.pszText = (LPWSTR)L"平台";
        SendMessageW(g_alertList, LVM_INSERTCOLUMNW, 0, (LPARAM)&col);
        col.cx = D(172); col.pszText = (LPWSTR)L"标题";
        SendMessageW(g_alertList, LVM_INSERTCOLUMNW, 1, (LPARAM)&col);
        col.cx = D(64); col.pszText = (LPWSTR)L"链接";
        SendMessageW(g_alertList, LVM_INSERTCOLUMNW, 2, (LPARAM)&col);''',
'''        SendMessageW(g_alertList, LVM_SETEXTENDEDLISTVIEWSTYLE, 0,
                     LVS_EX_FULLROWSELECT | LVS_EX_DOUBLEBUFFER);
        {
            HIMAGELIST il = ImageList_Create(1, D(24), ILC_COLOR32, 1, 1);
            SendMessageW(g_alertList, LVM_SETIMAGELIST, LVSIL_SMALL, (LPARAM)il);
        }
        col.mask = LVCF_TEXT | LVCF_WIDTH;
        col.cx = D(64); col.pszText = (LPWSTR)L"平台";
        SendMessageW(g_alertList, LVM_INSERTCOLUMNW, 0, (LPARAM)&col);
        col.cx = D(224); col.pszText = (LPWSTR)L"标题";
        SendMessageW(g_alertList, LVM_INSERTCOLUMNW, 1, (LPARAM)&col);''',
    '预警列表：去链接列 + 去网格 + 行高 24')

io.open(p, 'w', encoding='utf-8', newline='').write(s)
print('done')
