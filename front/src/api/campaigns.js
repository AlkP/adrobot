const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000/api/v1';

async function request(path, options = {}) {
    const res = await fetch(`${API_URL}${path}`, {
        headers: { 'Content-Type': 'application/json', ...options.headers },
        ...options,
    });
    if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        throw new Error(err.detail || `Ошибка сервера (${res.status})`);
    }
    return res.json();
}

export const campaignsApi = {
    getReferences: () => request('/references'),
    list: (offset = 0, limit = 50) => request(`/campaigns?offset=${offset}&limit=${limit}`),
    create: (data) => request('/campaigns', { method: 'POST', body: JSON.stringify(data) }),
    update: (id, data) => request(`/campaigns/${id}`, { method: 'PUT', body: JSON.stringify(data) }),
    remove: (id) => request(`/campaigns/${id}`, { method: 'DELETE' }),
    enable: (id) => request(`/campaigns/${id}/enable`, { method: 'POST' }),
    disable: (id) => request(`/campaigns/${id}/disable`, { method: 'POST' }),
    sync: () => request('/campaigns/sync', { method: 'POST' }),
    getStreams: (campaignId) => request(`/campaigns/${campaignId}/streams`),
    syncStreams: (campaignId) => request(`/campaigns/${campaignId}/streams/sync`, { method: 'POST' }),
    createStream: (campaignId, name, offerId) =>
        request(`/campaigns/${campaignId}/streams`, {
            method: 'POST',
            body: JSON.stringify({ name, offer_id: Number(offerId) }),
        }),
    deleteStream: (streamId) => request(`/streams/${streamId}`, { method: 'DELETE' }),
    saveStreamOffers: (streamId, offers) =>
        request(`/streams/${streamId}/offers`, {
            method: 'PUT',
            body: JSON.stringify({ offers }),
        }),
};
