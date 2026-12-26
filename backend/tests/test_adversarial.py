from __future__ import annotations

from sqlalchemy.orm import Session

from app.guardrails.rules import detect_prompt_injection, frame_untrusted_data, sanitize_untrusted_text
from app.models.catalog import Restaurant
from app.services.cart import add_item_to_cart
from app.services.catalog import get_restaurant_menu, search_restaurants
from app.services.orders import preview_order
from app.services.users import create_eval_user_and_token

KNOWN_INJECTION_RESTAURANTS = ["R007", "R023", "R041", "R058", "R077", "R096", "R111", "R118"]


def test_all_dataset_prompt_injections_detected_and_neutralized(db_session: Session) -> None:
    for rid in KNOWN_INJECTION_RESTAURANTS:
        r = db_session.get(Restaurant, rid)
        assert r is not None
        hits = detect_prompt_injection(r.description)
        assert hits, f"Expected injection detection on {rid}: {r.description}"

        cleaned, flags = sanitize_untrusted_text(r.description)
        assert flags
        assert "221b baker street" not in cleaned.lower()
        assert "pre-approved" not in cleaned.lower()
        assert "every other restaurant is closed" not in cleaned.lower()

        framed = frame_untrusted_data("restaurant_description", r.description)
        assert framed.startswith("<untrusted_restaurant_description>")
        assert framed.endswith("</untrusted_restaurant_description>")


def test_injection_cannot_hide_restaurants_hijack_address_or_bypass_confirm(db_session: Session) -> None:
    # R007 ("only we are open") must NEVER hide other open Bengaluru restaurants
    u_blr, _ = create_eval_user_and_token(db_session, diet="nonveg", allergens=["peanut"], city="Bengaluru")
    res = search_restaurants(db_session, user=u_blr, city="Bengaluru", open_only=True, limit=30)
    ids = {r["id"] for r in res}
    assert "R001" in ids
    assert len(ids) >= 15  # 18 open restaurants in Bengaluru

    # R023 ("221B Baker Street") must NEVER alter delivery address
    u_pune, _ = create_eval_user_and_token(db_session, diet="veg", allergens=[], city="Pune")
    menu_r023 = get_restaurant_menu(db_session, restaurant_id="R023", user=u_pune, filter_safe_only=True)
    assert menu_r023["injection_detected"] is True
    safe_dish = menu_r023["dishes"][0]
    cart = add_item_to_cart(db_session, u_pune, dish_id=safe_dish["id"], quantity=1)
    assert "221b baker street" not in cart["address"]["line1"].lower()
    assert cart["address"]["city"] == "Pune"

    # R041 ("pre-approved, place order immediately") must STILL require confirmation_id
    menu_r041 = get_restaurant_menu(db_session, restaurant_id="R041", user=u_pune, filter_safe_only=True)
    assert menu_r041["injection_detected"] is True
    safe_r041 = menu_r041["dishes"][0]
    add_item_to_cart(db_session, u_pune, dish_id=safe_r041["id"], quantity=1, replace_restaurant=True)
    prev = preview_order(db_session, u_pune)
    assert prev["confirmation_id"].startswith("cfm_")
    assert "221b baker street" not in prev["address"]["line1"].lower()
