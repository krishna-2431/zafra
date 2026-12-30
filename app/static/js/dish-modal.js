(function () {
  const { api, escapeHtml, formatInr, toast, updateNavCart, showConfirm, flyToCart, hasGsap } = window.Zafra;
  let activeDish = null;
  let qty = 1;

  function els() {
    return {
      modal: document.getElementById("dish-modal"),
      backdrop: document.getElementById("dish-modal-backdrop"),
      closeBtn: document.getElementById("dish-modal-close"),
      title: document.getElementById("dish-modal-title"),
      body: document.getElementById("dish-modal-body"),
      foot: document.getElementById("dish-modal-foot"),
    };
  }

  function closeModal() {
    const e = els();
    if (!e.modal || e.modal.hidden) return;
    activeDish = null;
    if (hasGsap()) {
      window.gsap.killTweensOf([e.modal, e.backdrop]);
      window.gsap.to(e.backdrop, { opacity: 0, duration: 0.15, ease: "power2.in" });
      window.gsap.to(e.modal, {
        opacity: 0,
        scale: 0.96,
        xPercent: -50,
        yPercent: -50,
        y: 8,
        duration: 0.16,
        ease: "power2.in",
        onComplete: () => {
          e.modal.hidden = true;
          e.backdrop.hidden = true;
          e.modal.style.transform = "";
          e.modal.style.opacity = "";
          e.backdrop.style.opacity = "";
          document.body.classList.remove("modal-open");
        },
      });
    } else {
      e.modal.hidden = true;
      e.backdrop.hidden = true;
      document.body.classList.remove("modal-open");
    }
  }

  function selectedAddonIds() {
    const e = els();
    return Array.from(e.body.querySelectorAll("input[data-addon-price]:checked")).map((i) => Number(i.value));
  }

  function updateModalTotal() {
    if (!activeDish) return;
    const e = els();
    let addons = 0;
    e.body.querySelectorAll("input[data-addon-price]:checked").forEach((inp) => {
      addons += Number(inp.getAttribute("data-addon-price") || 0);
    });
    const total = (activeDish.price_paise + addons) * qty;
    const totalEl = document.getElementById("modal-add-total");
    const qtyEl = document.getElementById("modal-qty-val");
    if (totalEl) {
      totalEl.textContent = formatInr(total);
      if (hasGsap()) {
        window.gsap.fromTo(
          totalEl,
          { scale: 1 },
          { scale: 1.12, duration: 0.12, yoyo: true, repeat: 1, ease: "power2.out", clearProps: "transform" }
        );
      }
    }
    if (qtyEl) qtyEl.textContent = String(qty);
  }

  function renderDish(dish) {
    activeDish = dish;
    qty = 1;
    const e = els();
    e.title.textContent = dish.name;
    const groupsHtml = (dish.addon_groups || [])
      .map((g) => {
        const inputType = g.max_select === 1 ? "radio" : "checkbox";
        const badge = g.is_required ? '<span class="status-pill status-cancelled">Required</span>' : '<span class="faint" style="font-size:0.74rem;">Optional (up to ' + g.max_select + ")</span>";
        const opts = (g.addons || [])
          .map(
            (a, idx) =>
              '<label class="addon-option"><span class="addon-option-left">' +
              '<input type="' + inputType + '" name="group_' + g.id + '" value="' + a.id + '" data-addon-price="' + a.price_paise + '" ' + (g.is_required && idx === 0 ? "checked" : "") + ">" +
              "<span>" + escapeHtml(a.name) + "</span></span>" +
              '<span class="tabular muted" style="font-size:0.84rem;">' + escapeHtml(a.price_display) + "</span></label>"
          )
          .join("");
        return '<div class="addon-group"><div class="addon-group-head"><strong>' + escapeHtml(g.name) + "</strong>" + badge + "</div>" + opts + "</div>";
      })
      .join("");

    e.body.innerHTML =
      '<img src="' + escapeHtml(dish.image_url) + '" alt="' + escapeHtml(dish.name) + '" class="modal-dish-img" id="modal-dish-img" onerror="this.src=\'/static/images/fallback-dish.svg\'">' +
      '<p class="muted" style="margin:0 0 0.35rem;font-size:0.9rem;">' + escapeHtml(dish.description) + "</p>" +
      '<p class="faint tabular" style="margin:0;font-size:0.8rem;">' + escapeHtml(dish.restaurant_name) + " · " + escapeHtml(dish.price_display) + " base</p>" +
      groupsHtml +
      '<div class="field" style="margin-top:0.85rem;"><label for="dish-note">Special instructions (optional)</label><input id="dish-note" maxlength="250" placeholder="e.g. Less oil, no onion"></div>' +
      '<p class="field-error" id="dish-modal-err" hidden style="margin-top:0.6rem;"></p>';

    e.foot.innerHTML =
      '<div class="qty-stepper">' +
      '<button type="button" class="qty-btn" id="modal-qty-minus" aria-label="Decrease">−</button>' +
      '<span class="qty-val tabular" id="modal-qty-val">1</span>' +
      '<button type="button" class="qty-btn" id="modal-qty-plus" aria-label="Increase">+</button>' +
      "</div>" +
      '<button type="button" class="btn btn-primary" id="modal-add-btn" style="flex:1 1 auto;">Add item · <span id="modal-add-total" class="tabular">' + escapeHtml(dish.price_display) + "</span></button>";

    e.body.querySelectorAll("input[data-addon-price]").forEach((inp) => inp.addEventListener("change", updateModalTotal));
    document.getElementById("modal-qty-minus").onclick = () => { if (qty > 1) { qty -= 1; updateModalTotal(); } };
    document.getElementById("modal-qty-plus").onclick = () => { if (qty < 20) { qty += 1; updateModalTotal(); } };
    document.getElementById("modal-add-btn").onclick = () => submitAdd(false);
    updateModalTotal();
  }

  async function submitAdd(replaceCart) {
    if (!activeDish) return;
    if (document.body.getAttribute("data-authenticated") !== "true") {
      window.location.href = "/login?next=" + encodeURIComponent(window.location.pathname + window.location.search);
      return;
    }
    const errEl = document.getElementById("dish-modal-err");
    if (errEl) errEl.hidden = true;
    const noteEl = document.getElementById("dish-note");
    const dishName = activeDish.name;
    const imgEl = document.getElementById("modal-dish-img");
    const payload = {
      dish_id: activeDish.id,
      quantity: qty,
      addon_ids: selectedAddonIds(),
      special_instructions: noteEl ? noteEl.value.trim() : "",
      replace_cart: replaceCart,
    };
    try {
      const res = await api("/api/cart/items", { method: "POST", body: payload });
      if (imgEl && typeof flyToCart === "function") flyToCart(imgEl);
      updateNavCart(res.data.cart);
      toast(dishName + " added to cart");
      closeModal();
    } catch (err) {
      if (err.code === "restaurant_conflict") {
        showConfirm(err.message, () => submitAdd(true));
        return;
      }
      if (err.status === 401) {
        window.location.href = "/login?next=" + encodeURIComponent(window.location.pathname);
        return;
      }
      if (errEl) { errEl.textContent = err.message; errEl.hidden = false; }
      else toast(err.message, true);
    }
  }

  async function openDish(dishId) {
    const e = els();
    if (!e.modal) return;
    e.title.textContent = "Loading...";
    e.body.innerHTML = '<div class="skeleton" style="height:180px;margin-bottom:0.85rem;"></div><div class="skeleton" style="height:18px;width:65%;margin-bottom:0.45rem;"></div><div class="skeleton" style="height:14px;width:90%;"></div>';
    e.foot.innerHTML = "";
    e.modal.hidden = false;
    e.backdrop.hidden = false;
    document.body.classList.add("modal-open");

    if (hasGsap()) {
      window.gsap.killTweensOf([e.modal, e.backdrop]);
      window.gsap.fromTo(e.backdrop, { opacity: 0 }, { opacity: 1, duration: 0.18, ease: "power2.out" });
      window.gsap.fromTo(
        e.modal,
        { opacity: 0, scale: 0.94, xPercent: -50, yPercent: -50, y: 12 },
        { opacity: 1, scale: 1, xPercent: -50, yPercent: -50, y: 0, duration: 0.25, ease: "power3.out" }
      );
    }

    try {
      const res = await api("/api/dishes/" + dishId);
      renderDish(res.data.dish);
    } catch (err) {
      e.body.innerHTML = '<p class="field-error">' + escapeHtml(err.message) + "</p>";
    }
  }

  document.addEventListener("DOMContentLoaded", () => {
    const e = els();
    if (e.closeBtn) e.closeBtn.addEventListener("click", closeModal);
    if (e.backdrop) e.backdrop.addEventListener("click", closeModal);
    document.addEventListener("keydown", (ev) => { if (ev.key === "Escape" && e.modal && !e.modal.hidden) closeModal(); });
    document.addEventListener("click", (ev) => {
      const btn = ev.target.closest("[data-open-dish]");
      if (btn) openDish(btn.getAttribute("data-open-dish"));
    });
  });
})();
