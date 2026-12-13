import { apiRequest } from "./client";

export function fetchUpcomingEvents() {
  return apiRequest("/api/events");
}

export function searchEvents(params) {
  return apiRequest("/api/events/search", { params });
}

export function createEvent(payload) {
  return apiRequest("/api/events", { method: "POST", body: payload });
}

export function updateEvent(eventId, payload) {
  return apiRequest(`/api/events/${eventId}`, { method: "PUT", body: payload });
}

export function deleteEvent(eventId) {
  return apiRequest(`/api/events/${eventId}`, { method: "DELETE" });
}

export function addEventSeats(eventId, payload) {
  return apiRequest(`/api/events/${eventId}/add-seats`, { method: "POST", body: payload });
}

export function cancelAllEventBookings(eventId, reason = "event_cancelled_by_admin") {
  return apiRequest(`/api/events/${eventId}/cancel-all-bookings`, {
    method: "POST",
    body: { reason },
  });
}

export function fetchEventBookings(eventId) {
  return apiRequest(`/api/events/${eventId}/bookings`);
}

export function previewEventBookingRefund(eventId, bookingId, params) {
  return apiRequest(`/api/events/${eventId}/bookings/${bookingId}/refund-preview`, {
    params,
  });
}

export function adminCancelEventBookingRefund(eventId, bookingId, payload) {
  return apiRequest(`/api/events/${eventId}/bookings/${bookingId}/cancel-refund`, {
    method: "POST",
    body: payload,
  });
}

export function pauseEventBooking(eventId) {
  return apiRequest(`/api/events/${eventId}/pause-booking`, { method: "POST" });
}

export function resumeEventBooking(eventId) {
  return apiRequest(`/api/events/${eventId}/resume-booking`, { method: "POST" });
}
