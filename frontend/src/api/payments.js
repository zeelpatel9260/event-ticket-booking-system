import { apiRequest } from "./client";

export function createRazorpayOrder(payload) {
  return apiRequest("/api/payments/create-order", { method: "POST", body: payload });
}

export function verifyRazorpayPaymentAndBook(payload) {
  return apiRequest("/api/payments/verify-and-book", { method: "POST", body: payload });
}

export function fetchMyPayments() {
  return apiRequest("/api/payments/me");
}
