def test_restaurant_pages_search_filters_and_pagination(client):
    for url in ("/", "/onboarding/1", "/onboarding/2", "/onboarding/3", "/home", "/restaurants", "/search", "/offers", "/help", "/login", "/register"):
        assert client.get(url).status_code == 200, url

    assert client.get("/onboarding/9").status_code == 404
    assert client.get("/nonexistent-route").status_code == 404

    r_all = client.get("/api/restaurants")
    assert r_all.status_code == 200
    assert r_all.get_json()["data"]["pagination"]["total"] == 2

    r_veg = client.get("/api/restaurants?diet=veg")
    assert r_veg.get_json()["data"]["pagination"]["total"] == 1
    assert r_veg.get_json()["data"]["restaurants"][0]["slug"] == "green-dosa"

    r_search = client.get("/api/search?q=butter")
    assert len(r_search.get_json()["data"]["dishes"]) == 1
    assert r_search.get_json()["data"]["restaurants"][0]["slug"] == "spice-kitchen"

    r_sort = client.get("/api/restaurants?sort=price_low")
    assert r_sort.get_json()["data"]["restaurants"][0]["slug"] == "green-dosa"

    r_page = client.get("/api/restaurants?page=1&per_page=1")
    assert len(r_page.get_json()["data"]["restaurants"]) == 1
    assert r_page.get_json()["data"]["pagination"]["pages"] == 2
