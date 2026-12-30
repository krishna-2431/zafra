(function () {
  const { api, toast, updateNavCart, showConfirm } = window.Zafra;

  document.addEventListener("DOMContentLoaded", () => {
    document.addEventListener("click", async (ev) => {
      const qtyBtn = ev.target.closest("[data-cart-qty]");
      if (qtyBtn) {
        const itemId = qtyBtn.getAttribute("data-cart-qty");
        const nextQty = Number(qtyBtn.getAttribute("data-next-qty"));
        try {
          const res = await api("/api/cart/items/" + itemId, { method: "PATCH", body: { quantity: nextQty } });
          updateNavCart(res.data.cart);
          window.location.reload();
        } catch (err) {
          toast(err.message, true);
        }
        return;
      }

      const applyChip = ev.target.closest("[data-apply-code]");
      if (applyChip) {
        const code = applyChip.getAttribute("data-apply-code");
        try {
          const res = await api("/api/coupons/validate", { method: "POST", body: { code, apply: true } });
          updateNavCart(res.data.cart);
          window.location.reload();
        } catch (err) {
          const msg = document.getElementById("coupon-msg");
          if (msg) { msg.textContent = err.message; msg.hidden = false; }
          toast(err.message, true);
        }
        return;
      }

      const reorderBtn = ev.target.closest("[data-reorder-id]");
      if (reorderBtn) {
        const orderId = reorderBtn.getAttribute("data-reorder-id");
        async function doReorder(replaceCart) {
          try {
            const res = await api("/api/orders/" + orderId + "/reorder", {
              method: "POST",
              body: { replace_cart: replaceCart },
            });
            updateNavCart(res.data.cart);
            window.location.href = "/cart";
          } catch (err) {
            if (err.status === 409 && !replaceCart) {
              showConfirm(err.message, () => doReorder(true));
              return;
            }
            toast(err.message, true);
          }
        }
        doReorder(false);
      }
    });

    const clearBtn = document.getElementById("clear-cart-btn");
    if (clearBtn) {
      clearBtn.addEventListener("click", async () => {
        try {
          const res = await api("/api/cart", { method: "DELETE" });
          updateNavCart(res.data.cart);
          window.location.reload();
        } catch (err) {
          toast(err.message, true);
        }
      });
    }

    const couponForm = document.getElementById("coupon-form");
    if (couponForm) {
      couponForm.addEventListener("submit", async (ev) => {
        ev.preventDefault();
        const input = document.getElementById("coupon-code-input");
        const msg = document.getElementById("coupon-msg");
        if (msg) msg.hidden = true;
        try {
          const res = await api("/api/coupons/validate", {
            method: "POST",
            body: { code: input.value.trim(), apply: true },
          });
          updateNavCart(res.data.cart);
          window.location.reload();
        } catch (err) {
          if (msg) { msg.textContent = err.message; msg.hidden = false; }
          toast(err.message, true);
        }
      });
    }

    const removeCouponBtn = document.getElementById("remove-coupon-btn");
    if (removeCouponBtn) {
      removeCouponBtn.addEventListener("click", async () => {
        try {
          const res = await api("/api/coupons", { method: "DELETE" });
          updateNavCart(res.data.cart);
          window.location.reload();
        } catch (err) {
          toast(err.message, true);
        }
      });
    }
  });
})();
