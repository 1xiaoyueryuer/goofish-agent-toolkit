"""pytest 公共装置：把仓库根加进 sys.path，并把状态/输出目录隔离到 tmp。

所有测试都必须在**没有网络、没有浏览器**的情况下通过 —— 这是这个项目的底线：
能离线验证的只有两件事：字段解析对不对、判读规则对不对。
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


@pytest.fixture()
def isolated_env(tmp_path, monkeypatch):
    """把 state/output 重定向到 tmp，避免测试污染真实桌面目录。"""
    monkeypatch.setenv("GOOFISH_STATE_DIR", str(tmp_path / "state"))
    monkeypatch.setenv("GOOFISH_OUTPUT_DIR", str(tmp_path / "out"))
    from goofish_agent.adapters import paths
    paths.reset_cache()
    yield tmp_path
    paths.reset_cache()


@pytest.fixture()
def sample_payload():
    """一条与真实响应同构的搜索 payload（字段路径来自实采，别随意改）。"""
    def _node(item_id="812345678901", price="19.9", want="2167人想要", title="简历优化 一对一"):
        return {
            "data": {
                "item": {
                    "main": {
                        "exContent": {
                            "detailParams": {
                                "itemId": item_id,
                                "title": title,
                                "soldPrice": price,
                                "userNick": "卖家昵称",
                            },
                            "area": "浙江 杭州",
                            "fishTags": {
                                "r3": {
                                    "tagList": [
                                        {"data": {"content": want}},
                                        {"data": {"content": "回复超快"}},
                                    ]
                                }
                            },
                        },
                        "clickParam": {
                            "args": {
                                "price": price,
                                "wantNum": "0",
                                "publishTime": "1760000000000",
                                "tbCatId": "50023914",
                                "item_id": item_id,
                            }
                        },
                    }
                }
            }
        }

    return {
        "api": "mtop.taobao.idlemtopsearch.pc.search",
        "data": {
            "resultList": [
                _node(),
                _node(item_id="820000000002", price="", want="无标签", title="另一个商品"),
                _node(item_id="812345678901", price="99", want="5人想要", title="重复的 id"),
            ],
            "resultInfo": {"hasNextPage": False},
        },
    }
