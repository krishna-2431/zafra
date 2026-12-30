(function () {
  const { api, toast } = window.Zafra;

  document.addEventListener("DOMContentLoaded", () => {
    const checkoutForm = document.getElementById("checkout-form");
    if (checkoutForm) {
      checkoutForm.addEventListener("submit", async (ev) => {
        ev.preventDefault();
        const errBox = document.getElementById("checkout-error");
        const submitBtn = document.getElementById("place-order-btn");
        if (errBox) errBox.hidden = true;
        const addrInput = checkoutForm.querySelector('input[name="address_id"]:checked');
        const payInput = checkoutForm.querySelector('input[name="payment_method"]:checked');
        const notesInput = document.getElementById("notes");
        if (!addrInput) {
          if (errBox) { errBox.textContent = "Please select a delivery address."; errBox.hidden = false; }
          return;
        }
        submitBtn.disabled = true;
        submitBtn.textContent = "Placing order...";
        try {
          const res = await api("/api/orders", {
            method: "POST",
            body: {
              address_id: Number(addrInput.value),
              payment_method: payInput ? payInput.value : "cod",
              notes: notesInput ? notesInput.value.trim() : "",
              idempotency_key: checkoutForm.getAttribute("data-idempotency-key") || "",
            },
          });
          window.location.href = res.data.redirect_url;
        } catch (err) {
          if (errBox) { errBox.textContent = err.message; errBox.hidden = false; }
          toast(err.message, true);
          submitBtn.disabled = false;
          submitBtn.textContent = "Place Order";
        }
      });
    }

    const paymentActions = document.getElementById("payment-actions");
    if (paymentActions) {
      const orderId = Number(paymentActions.getAttribute("data-order-id"));
      let attemptCount = 0;
      const baseKey = paymentActions.getAttribute("data-payment-key");
      const statusBox = document.getElementById("payment-status-box");

      paymentActions.addEventListener("click", async (ev) => {
        const btn = ev.target.closest("[data-sim-outcome]");
        if (!btn) return;
        const outcome = btn.getAttribute("data-sim-outcome");
        attemptCount += 1;
        const buttons = paymentActions.querySelectorAll("button");
        buttons.forEach((b) => (b.disabled = true));
        if (statusBox) {
          statusBox.className = "alert alert-warning";
          statusBox.textContent = "Processing simulated payment...";
          statusBox.hidden = false;
        }
        try {
          const res = await api("/api/payments/mock", {
            method: "POST",
            body: { order_id: orderId, outcome, idempotency_key: baseKey + "-" + attemptCount },
          });
          if (res.data.payment.status === "succeeded") {
            window.location.href = res.data.redirect_url;
          } else {
            if (statusBox) {
              statusBox.className = "alert alert-error";
              statusBox.textContent = "Simulated payment failed. You can retry or switch to Cash on Delivery.";
            }
            buttons.forEach((b) => (b.disabled = false));
          }
        } catch (err) {
          if (statusBox) {
            statusBox.className = "alert alert-error";
            statusBox.textContent = err.message;
          }
          buttons.forEach((b) => (b.disabled = false));
        }
      });
    }
  });
})();
