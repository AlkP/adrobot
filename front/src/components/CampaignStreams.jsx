import { useEffect, useState } from 'react';
import { campaignsApi } from '../api/campaigns';

function recalculateShares(offersList) {
    const active = offersList.filter((o) => o.is_active);
    if (active.length === 0) return offersList;

    const pinnedSum = active
        .filter((o) => o.is_pinned)
        .reduce((sum, o) => sum + Number(o.share || 0), 0);

    const unpinned = active.filter((o) => !o.is_pinned);
    if (unpinned.length === 0) return offersList;

    const remaining = Math.max(0, 100 - pinnedSum);
    const baseShare = Math.floor(remaining / unpinned.length);
    const remainder = remaining % unpinned.length;

    const shareMap = new Map();
    unpinned.forEach((item, idx) => {
        const extra = idx >= unpinned.length - remainder ? 1 : 0;
        shareMap.set(item.offer_id, baseShare + extra);
    });

    return offersList.map((o) =>
        !o.is_active || o.is_pinned ? o : { ...o, share: shareMap.get(o.offer_id) ?? 0 }
    );
}

function StreamBlock({ stream, allOffers, onSaved, onDeleted }) {
    const [originalOffers, setOriginalOffers] = useState(stream.offers || []);
    const [draftOffers, setDraftOffers] = useState(stream.offers || []);
    const [saving, setSaving] = useState(false);
    const [error, setError] = useState('');
    const [searchQuery, setSearchQuery] = useState('');
    const [selectedOfferId, setSelectedOfferId] = useState('');
    const [showDropdown, setShowDropdown] = useState(false);

    useEffect(() => {
        setOriginalOffers(stream.offers || []);
        setDraftOffers(stream.offers || []);
    }, [stream]);

    // Пункт 1: Если массив offers пустой — выводим только строку без редактирования
    if (!originalOffers || originalOffers.length === 0) {
        return (
            <div className="stream-empty">
                <span>stream: {stream.name} ( stream_id: {stream.keitaro_id} )</span>
                <button className="btn btn-sm btn-danger" onClick={() => onDeleted(stream)}>
                    Удалить
                </button>
            </div>
        );
    }

    const isDirty = JSON.stringify(draftOffers) !== JSON.stringify(originalOffers);

    const getOfferName = (id) => {
        const found = allOffers.find((o) => o.id === id);
        return found ? `${found.name} (ID: ${id})` : `Offer #${id}`;
    };

    const handleToggleDelete = (offerId) => {
        const updated = draftOffers.map((o) =>
            o.offer_id === offerId ? { ...o, is_active: !o.is_active, is_pinned: false } : o
        );
        setDraftOffers(recalculateShares(updated));
    };

    const handleTogglePin = (offerId) => {
        setDraftOffers(
            draftOffers.map((o) => (o.offer_id === offerId ? { ...o, is_pinned: !o.is_pinned } : o))
        );
    };

    const handleAddOffer = () => {
        const idToAdd = Number(selectedOfferId || searchQuery.trim());
        if (!idToAdd) return;

        if (!allOffers.find((o) => o.id === idToAdd)) {
            setError(`Оффер с ID ${idToAdd} не найден в справочнике`);
            return;
        }

        setError('');
        const existing = draftOffers.find((o) => o.offer_id === idToAdd);
        let updated;

        if (existing) {
            if (existing.is_active) {
                setError('Этот оффер уже активен в потоке');
                return;
            }
            updated = draftOffers.map((o) =>
                o.offer_id === idToAdd ? { ...o, is_active: true, is_pinned: false } : o
            );
        } else {
            updated = [...draftOffers, { offer_id: idToAdd, share: 0, is_active: true, is_pinned: false }];
        }

        setDraftOffers(recalculateShares(updated));
        setSearchQuery('');
        setSelectedOfferId('');
        setShowDropdown(false);
    };

    const handleSendToKt = async () => {
        setSaving(true);
        setError('');
        try {
            const updatedStream = await campaignsApi.saveStreamOffers(stream.id, draftOffers);
            setOriginalOffers(updatedStream.offers);
            setDraftOffers(updatedStream.offers);
            if (onSaved) onSaved(updatedStream);
        } catch (e) {
            setError(e.message);
        } finally {
            setSaving(false);
        }
    };
    const filteredOffers = searchQuery.trim()
        ? allOffers.filter((o) => String(o.id).includes(searchQuery.trim())).slice(0, 15)
        : [];

    return (
        <div className={`stream-card ${isDirty ? 'is-dirty' : ''}`}>
            <div className="stream-header">
                <div className="stream-title">
                    Поток: {stream.name} <span style={{ color: '#64748b', fontWeight: 400 }}>(ID: {stream.keitaro_id})</span>
                </div>
                <div className="stream-dirty-actions">
                    {isDirty && (
                        <>
                            <button className="btn btn-sm btn-primary" onClick={handleSendToKt} disabled={saving}>
                                {saving ? 'Отправка...' : 'Отправить в KT'}
                            </button>
                            <button className="btn btn-sm" onClick={() => { setDraftOffers(originalOffers); setError(''); }}>
                                Отменить
                            </button>
                        </>
                    )}
                    <button className="btn btn-sm btn-danger" onClick={() => onDeleted(stream)}>Удалить поток</button>
                </div>
            </div>

            {error && <div className="alert-error" style={{ padding: '6px 10px', marginBottom: 8 }}>{error}</div>}

            <table>
                <tbody>
                {draftOffers.map((item) => {
                    const orig = originalOffers.find((o) => o.offer_id === item.offer_id);
                    const isPendingDel = !item.is_active && !(orig && !orig.is_active);
                    return (
                        <tr key={item.offer_id} className={!item.is_active ? 'row-deleted' : ''}>
                            <td style={{ width: '55%' }}>{getOfferName(item.offer_id)}</td>
                            <td style={{ width: '20%' }}>
                                {item.is_active ? (
                                    <>
                                        <strong>{item.share}%</strong>
                                        <button type="button" className={`pin-btn ${item.is_pinned ? 'pinned' : ''}`} onClick={() => handleTogglePin(item.offer_id)}>📌</button>
                                    </>
                                ) : <span>0%</span>}
                            </td>
                            <td style={{ width: '25%', textAlign: 'right' }}>
                                <button type="button" className={`btn btn-sm ${item.is_active ? 'btn-danger' : ''}`} onClick={() => handleToggleDelete(item.offer_id)}>
                                    {item.is_active ? 'Удалить' : isPendingDel ? 'Отменить' : 'Вернуть'}
                                </button>
                            </td>
                        </tr>
                    );
                })}
                </tbody>
            </table>

            <div className="offer-search-bar">
                <input className="form-control" placeholder="Введите ID оффера (например, 112)..." value={searchQuery} onFocus={() => setShowDropdown(true)} onChange={(e) => { setSearchQuery(e.target.value); setSelectedOfferId(''); setShowDropdown(true); }} />
                <button type="button" className="btn btn-primary" onClick={handleAddOffer}>Добавить</button>
                {showDropdown && filteredOffers.length > 0 && (
                    <div className="search-dropdown">
                        {filteredOffers.map((off) => (
                            <div key={off.id} className="search-option" onClick={() => { setSelectedOfferId(off.id); setSearchQuery(`${off.id} — ${off.name}`); setShowDropdown(false); }}>
                                <strong>#{off.id}</strong> — {off.name}
                            </div>
                        ))}
                    </div>
                )}
            </div>
        </div>
    );
}

export default function CampaignStreams({ campaignId, allOffers }) {
    const [streams, setStreams] = useState([]);
    const [loading, setLoading] = useState(true);
    const [syncing, setSyncing] = useState(false);

    // Модалка создания потока
    const [isModalOpen, setIsModalOpen] = useState(false);
    const [newName, setNewName] = useState('');
    const [offerQuery, setOfferQuery] = useState('');
    const [selectedOfferId, setSelectedOfferId] = useState('');
    const [creating, setCreating] = useState(false);
    const [modalError, setModalError] = useState('');

    const loadStreams = async () => {
        setLoading(true);
        try {
            let data = await campaignsApi.getStreams(campaignId);
            if (data.length === 0) data = await campaignsApi.syncStreams(campaignId);
            setStreams(data);
        } finally {
            setLoading(false);
        }
    };

    useEffect(() => { loadStreams(); }, [campaignId]);

    const handleCreateSubmit = async (e) => {
        e.preventDefault();
        const offerId = Number(selectedOfferId || offerQuery.trim());
        if (!offerId || !allOffers.find((o) => o.id === offerId)) {
            setModalError('Выберите корректный ID оффера из справочника');
            return;
        }
        setCreating(true);
        setModalError('');
        try {
            const created = await campaignsApi.createStream(campaignId, newName.trim(), offerId);
            setStreams((prev) => [...prev, created]);
            setIsModalOpen(false);
            setNewName('');
            setOfferQuery('');
            setSelectedOfferId('');
        } catch (err) {
            setModalError(err.message);
        } finally {
            setCreating(false);
        }
    };

    const handleDeleteStream = async (stream) => {
        if (!window.confirm(`Удалить поток «${stream.name}» из Keitaro?`)) return;
        await campaignsApi.deleteStream(stream.id);
        setStreams((prev) => prev.filter((s) => s.id !== stream.id));
    };
    const matchedOffers = offerQuery.trim()
        ? allOffers
            .filter((o) => String(o.id).includes(offerQuery.trim()) || o.name.toLowerCase().includes(offerQuery.trim().toLowerCase()))
            .slice(0, 12)
        : [];

    return (
        <div className="streams-panel">
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 12 }}>
                <strong style={{ fontSize: 13, color: '#475569' }}>Потоки кампании</strong>
                <div style={{ display: 'flex', gap: 8 }}>
                    <button className="btn btn-sm btn-primary" onClick={() => setIsModalOpen(true)}>+ Поток</button>
                    <button className="btn btn-sm" onClick={async () => { setSyncing(true); setStreams(await campaignsApi.syncStreams(campaignId)); setSyncing(false); }} disabled={syncing}>
                        {syncing ? 'Обновление...' : '↻ Синхронизировать с KT'}
                    </button>
                </div>
            </div>

            {loading ? <div style={{ fontSize: 13, color: '#64748b' }}>Загрузка потоков...</div> : streams.length === 0 ? (
                <div style={{ fontSize: 13, color: '#64748b' }}>У этой кампании пока нет потоков</div>
            ) : (
                streams.map((st) => (
                    <StreamBlock key={st.id} stream={st} allOffers={allOffers} onDeleted={handleDeleteStream} onSaved={(upd) => setStreams((prev) => prev.map((i) => (i.id === upd.id ? upd : i)))} />
                ))
            )}

            {isModalOpen && (
                <div className="modal-backdrop" onClick={() => setIsModalOpen(false)}>
                    <div className="modal" onClick={(e) => e.stopPropagation()}>
                        <h2>Новый поток</h2>
                        {modalError && <div className="alert-error">{modalError}</div>}
                        <form onSubmit={handleCreateSubmit}>
                            <div className="form-group">
                                <label>Название потока *</label>
                                <input className="form-control" required placeholder="Main Stream" value={newName} onChange={(e) => setNewName(e.target.value)} />
                            </div>
                            <div className="form-group" style={{ position: 'relative' }}>
                                <label>Стартовый оффер (поиск по ID или названию) *</label>
                                <input className="form-control" required placeholder="Введите ID (например, 112)..." value={offerQuery} onChange={(e) => { setOfferQuery(e.target.value); setSelectedOfferId(''); }} />
                                {matchedOffers.length > 0 && !selectedOfferId && (
                                    <div className="search-dropdown" style={{ right: 0 }}>
                                        {matchedOffers.map((off) => (
                                            <div key={off.id} className="search-option" onClick={() => { setSelectedOfferId(off.id); setOfferQuery(`${off.id} — ${off.name}`); }}>
                                                <strong>#{off.id}</strong> — {off.name}
                                            </div>
                                        ))}
                                    </div>
                                )}
                            </div>
                            <div className="modal-footer">
                                <button type="button" className="btn" onClick={() => setIsModalOpen(false)}>Отмена</button>
                                <button type="submit" className="btn btn-primary" disabled={creating}>{creating ? 'Создание...' : 'Создать'}</button>
                            </div>
                        </form>
                    </div>
                </div>
            )}
        </div>
    );
}
