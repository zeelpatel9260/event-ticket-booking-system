import { apiRequest } from "./client";

export function fetchMyBookings() {
  return apiRequest("/api/bookings/me");
}

export function previewMyBookingRefund(bookingId) {
  return apiRequest(`/api/bookings/${bookingId}/refund-preview`);
}

export function cancelBooking(bookingId) {
  return apiRequest(`/api/bookings/${bookingId}/cancel`, { method: "POST" });
}
