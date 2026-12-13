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
