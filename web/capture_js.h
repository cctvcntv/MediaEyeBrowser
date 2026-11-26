// 采集注入脚本（零依赖）：内容观察器 + 搜索结果卡识别 + 卡片/评论抽取
#pragma once
#ifndef MEDIAEYE_CAPTURE_JS_H
#define MEDIAEYE_CAPTURE_JS_H

// 页面 document-start 注入：MutationObserver + 捕获阶段 scroll + 轮询兜底
extern const wchar_t* const kContentWatchJs;

#endif
