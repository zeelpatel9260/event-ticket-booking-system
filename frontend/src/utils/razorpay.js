const RAZORPAY_SCRIPT_URL = "https://checkout.razorpay.com/v1/checkout.js";

export function loadRazorpayScript() {
  return new Promise((resolve) => {
    if (window.Razorpay) {
      resolve(true);
      return;
    }
    const existing = document.querySelector(`script[src="${RAZORPAY_SCRIPT_URL}"]`);
    if (existing) {
      existing.addEventListener("load", () => resolve(true));
      existing.addEventListener("error", () => resolve(false));
      return;
    }
    const script = document.createElement("script");
    script.src = RAZORPAY_SCRIPT_URL;
    script.async = true;
    script.onload = () => resolve(true);
    script.onerror = () => resolve(false);
    document.body.appendChild(script);
  });
}

/**
 * Open Razorpay Test-Mode Checkout gateway and resolve with payment verification payload.
 */
export async function openRazorpayCheckout({ order, user }) {
  const loaded = await loadRazorpayScript();
  if (!loaded || !window.Razorpay) {
    throw new Error("Unable to load Razorpay Checkout SDK. Please check your network.");
  }

  return new Promise((resolve, reject) => {
    const options = {
      key: order.razorpay_key_id,
      amount: order.amount_paise,
      currency: "INR",
      name: "TicketVerse India",
      description: `Tickets for ${order.event_name}`,
      order_id: order.razorpay_order_id,
      prefill: {
        name: user?.name || "",
        email: user?.email || "",
      },
      notes: {
        event_id: order.event_id,
        payment_id: order.payment_id,
      },
      theme: {
        color: "#4f46e5",
      },
      handler: (response) => {
        resolve({
          razorpay_order_id: response.razorpay_order_id,
          razorpay_payment_id: response.razorpay_payment_id,
          razorpay_signature: response.razorpay_signature,
        });
      },
      modal: {
        ondismiss: () => {
          reject(new Error("Razorpay payment was cancelled before completion."));
        },
      },
    };

    const rzp = new window.Razorpay(options);
    rzp.on("payment.failed", (resp) => {
      reject(new Error(resp?.error?.description || "Razorpay payment failed."));
    });
    rzp.open();
  });
}
