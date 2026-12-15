from app.core import templates


def test_the_whatsapp_link_uses_the_full_number_in_digits():
    assert templates.whatsapp_link("254712345678") == "https://wa.me/254712345678"


def test_the_accept_notice_names_the_accepter_and_links_to_them():
    text = templates.accepted_notice("Mary Wanjiku", "254722010203")
    assert "Mary accepted your request" in text
    assert "https://wa.me/254722010203" in text
    assert "Wanjiku" not in text  