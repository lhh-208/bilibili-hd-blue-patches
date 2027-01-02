#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ui37: 搜索结果页恢复「专栏」页签（服务端 nav 不再下发时本地补回）。

现象：横屏/竖屏搜索任意关键词，结果页顶部只剩 综合 / 番剧 / 直播 / 用户 / 影视，没有「专栏」入口，
无法刷专栏搜索结果。

根因：搜索接口 /x/v2/search 返回的 data.nav 列表里没有 type=6（PageTypes.PAGE_COLUME）项；
BiliMainSearchResultFragment.to(SearchResultAll, Z) 直接按 nav 构建 PagerSlidingTabStrip + 页面列表，
nav 缺项就没有专栏页签。客户端本身的专栏搜索链路是完整的：PageTypes.PAGE_COLUME=6、
pageProviderUri=bilibili://search-result/column、路由到 SearchResultColumnFragment、
column/api/search/a->b 独立请求专栏数据。

修复：新增 Java helper scripts/java/tv/danmaku/bilibilihd/ui/HDSearchColumnTabHelper.java（反射，编译进
classes25.dex），在 BiliMainSearchResultFragment.to() 进入后（nav 判空之前/之后均可，helper 自身判空）
调用 HDSearchColumnTabHelper.ensureColumnTab(fragment, result)：
  - 遍历 result.nav，若已有 type==6 项则不处理（幂等）；
  - 否则 new SearchResultAll$NavInfo()：name=字符串资源 search_result_tag_artical（专栏），type=6，
    total/pages/show_more=0，追加到 nav 末尾；
  - 后续页签渲染、路由、专栏 API 全部走原生代码，无需新增 smali 逻辑。

脚本只改 smali（hook 加 marker hdUi37SearchColumnTab），幂等；首次备份到 work/orig_ui37_backup/。
必须在 ui26 等会重写整个 smali 的脚本之后执行（ui37 追加在流水线末尾）。
"""
import os
import shutil

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'work', 'apktool-out')
HELPER_REL = 'scripts/java/tv/danmaku/bilibilihd/ui/HDSearchColumnTabHelper.java'
HELPER = os.path.join(ROOT, HELPER_REL)
FRAG_REL = 'smali_classes9/com/bilibili/search/result/BiliMainSearchResultFragment.smali'
FRAG = os.path.join(OUT, FRAG_REL)
BACKUP = os.path.join(ROOT, 'work', 'orig_ui37_backup')
MARK = 'hdUi37SearchColumnTab'
PREFIX = '[ui37] '

OLD = '''    .line 4
    :cond_0
    iget-object v0, p1, Lcom/bilibili/search/api/SearchResultAll;->nav:Ljava/util/ArrayList;'''

NEW = '''    .line 4
    :cond_0
    # hdUi37SearchColumnTab: 服务端 nav 不下发专栏(type=6)时本地补回原生专栏搜索页签

    invoke-static {p0, p1}, Ltv/danmaku/bilibilihd/ui/HDSearchColumnTabHelper;->ensureColumnTab(Ljava/lang/Object;Ljava/lang/Object;)V

    iget-object v0, p1, Lcom/bilibili/search/api/SearchResultAll;->nav:Ljava/util/ArrayList;'''


def main():
    if not os.path.exists(HELPER):
        raise SystemExit(PREFIX + 'FAIL missing ' + HELPER_REL)
    htxt = open(HELPER, encoding='utf-8').read()
    if MARK not in htxt:
        raise SystemExit(PREFIX + 'FAIL ' + HELPER_REL + ' missing marker ' + MARK)
    if not os.path.exists(FRAG):
        raise SystemExit(PREFIX + 'FAIL missing ' + FRAG_REL)
    txt = open(FRAG, encoding='utf-8').read()
    if MARK in txt:
        print(PREFIX + 'SKIP search column tab hook already applied')
        return
    n = txt.count(OLD)
    if n != 1:
        raise SystemExit('%sFAIL anchor to() head count=%d (expected 1)' % (PREFIX, n))
    txt = txt.replace(OLD, NEW, 1)
    if MARK not in txt:
        raise SystemExit(PREFIX + 'FAIL marker missing after patch')
    if not os.path.exists(os.path.join(BACKUP, 'BiliMainSearchResultFragment.smali')):
        os.makedirs(BACKUP, exist_ok=True)
        shutil.copy2(FRAG, os.path.join(BACKUP, 'BiliMainSearchResultFragment.smali'))
    open(FRAG, 'w', encoding='utf-8', newline='\n').write(txt)
    print(PREFIX + 'APPLIED search result column tab injection hook (HDSearchColumnTabHelper)')


if __name__ == '__main__':
    main()
