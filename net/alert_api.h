// 预警信息同步 API（只读 HTTP，供其他系统读取预警）
// 端点：/api/health | /api/stats | /api/alerts?limit=&offset=&platform=&since_id=&content=1 | /api/alerts/<id>
// 授权：IP 白名单/黑名单；127.0.0.1 永远放行
#pragma once
#ifndef MEDIAEYE_ALERT_API_H
#define MEDIAEYE_ALERT_API_H

#include <winsock2.h>
#include <ws2tcpip.h>
#include <string>
#include <atomic>
#include <thread>
#include "../core.h"

#pragma comment(lib, "ws2_32.lib")

// 配置状态（工作台「系统设置 → 同步预警」可改；持久化在 mediaeye.ini 的 sync_* 键）
extern bool        g_syncEnabled;
extern std::string g_syncBindIp;
extern int         g_syncPort;
extern int         g_syncAclMode;
extern std::string g_syncAclList;
extern std::string g_syncLastReq;
extern int         g_syncReqCount;
extern std::string g_syncToken;      // 访问令牌（非本机请求必须携带）

void        LoadSyncFromIni();
void        SaveSyncToIni();
std::string SyncStart();      // 启动/重启监听，返回状态文案
void        SyncStop();
Json        SyncBuildState(); // 供面板 sync_state 渲染
std::string SyncResetToken();  // 重置令牌（面板「重置」按钮）
bool        SyncIsLocal(const std::string& ip);   // 本机免令牌

#endif
