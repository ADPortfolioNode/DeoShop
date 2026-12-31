from backend import wholesale
ITEM={"id":"x1","title":"StainlessDeoism Art T-Shirt","category":"t-shirts","tags":["art"],
 "requested_price":50,"buy_in":20,"photos":["p"],"description":"d",
 "meta":{"source_system":"stainlessdeoism","size":"M","sku":"SD1"}}
def test_segments_ranked_dynamic():
    r=wholesale.franchise_custom_art(ITEM,[])
    assert r["counts"]["segments"]==len(wholesale.FRANCHISE_SEGMENTS)
    assert r["segments"][0]["fit_pct"]>=r["segments"][-1]["fit_pct"]
    assert all(s["badge"]=="OPEN BY HAND" and s["url"].startswith("https://www.google.com/search") for s in r["segments"])
def test_draft_only_no_send_pricing():
    r=wholesale.franchise_custom_art(ITEM,[])
    assert "DRAFT ONLY" in r["pitch_draft"] and "Nothing sent" in r["pitch_draft"]
    assert "$25/unit" in r["pitch_draft"]  # cost 20 + 5
    assert [s["title"] for s in r["steps"]]==["Find","Qualify","Market","Draft","Pilot gate","Roll out"]
def test_unknown_cost_not_guessed():
    r=wholesale.franchise_custom_art({**ITEM,"buy_in":None},[])
    assert "after Printful cost known" in r["pitch_draft"]
