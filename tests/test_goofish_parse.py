"""字段解析：所有断言都对应"实采验证过的事实"。"""
from __future__ import annotations

from goofish_agent.adapters.goofish import (
    has_next_page,
    merge_items,
    parse_item,
    parse_search_payload,
)


def test_parse_item_basic(sample_payload):
    rows = parse_search_payload(sample_payload)
    assert len(rows) == 3                      # 解析层不去重，merge_items 才去重
    first = rows[0]
    assert first["item_id"] == "812345678901"
    assert first["title"] == "简历优化 一对一"
    assert first["price"] == 19.9
    assert first["want"] == 2167
    assert first["area"] == "浙江 杭州"
    assert first["nick"] == "卖家昵称"


def test_want_comes_from_tag_text_not_want_num(sample_payload):
    """wantNum 在真实数据里常为 "0"，必须从标签文案解析。"""
    node = sample_payload["data"]["resultList"][1]
    node["data"]["item"]["main"]["clickParam"]["args"]["wantNum"] = "9999"
    row = parse_item(node)
    assert row["want"] is None           # 文案里没有 "N人想要"，就不该编一个数出来


def test_empty_price_becomes_none(sample_payload):
    rows = parse_search_payload(sample_payload)
    assert rows[1]["price"] is None      # soldPrice 为 "" → None，不是 0


def test_shade_variant_is_ignored(sample_payload):
    """`.shade` 变体的 resultList 恒为空；如果抓错接口，必须表现为"0 条"而不是报错。"""
    body = dict(sample_payload)
    body["api"] = "mtop.taobao.idlemtopsearch.pc.search.shade"
    assert parse_search_payload(body) == []


def test_missing_structure_returns_none():
    assert parse_item({"data": {}}) is None
    assert parse_item({}) is None
    assert parse_item({"data": {"item": {"main": {}}}}) is None


def test_merge_items_dedupes(sample_payload):
    rows = parse_search_payload(sample_payload)
    rows2 = parse_search_payload(sample_payload)
    merged = merge_items([rows, rows2, rows])
    assert len(merged) == 2
    assert {r["item_id"] for r in merged} == {"812345678901", "820000000002"}


def test_has_next_page(sample_payload):
    assert has_next_page(sample_payload) is False
    assert has_next_page({}) is None


def test_price_as_number_and_comma_string():
    def node(price):
        return {"data": {"item": {"main": {
            "exContent": {"detailParams": {"itemId": "1", "title": "t", "soldPrice": price}},
            "clickParam": {"args": {}},
        }}}}
    assert parse_item(node(9.9))["price"] == 9.9
    assert parse_item(node("1,299.00"))["price"] == 1299.0
    assert parse_item(node("面议"))["price"] is None
