import { useEffect, useState } from 'react';
import { campaignsApi } from './api/campaigns';

const EMPTY_FORM = {
    name: '',
    alias: '',
    group_id: '',
    traffic_source_id: '',
    domain_id: '',
};

export default function App() {
    const [campaigns, setCampaigns] = useState([]);
    const [refs, setRefs] = useState({ groups: [], traffic_sources: [], domains: [] });
    const [offset, setOffset] = useState(0);
    const limit = 20;

    const [loading, setLoading] = useState(true);
    const [error, setError] = useState('');

    // Модальное окно создания/редактирования
    const [isModalOpen, setIsModalOpen] = useState(false);
    const [editingId, setEditingId] = useState(null);
    const [form, setForm] = useState(EMPTY_FORM);
    const [saving, setSaving] = useState(false);

    const loadData = async (currentOffset = offset) => {
        setLoading(true);
        setError('');
        try {
            const [listData, refsData] = await Promise.all([
                campaignsApi.list(currentOffset, limit),
                campaignsApi.getReferences(),
            ]);
            setCampaigns(listData);
            setRefs(refsData);
        } catch (e) {
            setError(e.message);
        } finally {
            setLoading(false);
        }
    };

    useEffect(() => {
        loadData(offset);
    }, [offset]);

    const openCreateModal = () => {
        setEditingId(null);
        setForm(EMPTY_FORM);
        setIsModalOpen(true);
    };

    const openEditModal = (camp) => {
        setEditingId(camp.id);
        setForm({
            name: camp.name || '',
            alias: camp.alias || '',
            group_id: camp.group_id || '',
            traffic_source_id: camp.traffic_source_id || '',
            domain_id: camp.domain_id || '',
        });
        setIsModalOpen(true);
    };

    const handleSubmit = async (e) => {
        e.preventDefault();
        setSaving(true);
        setError('');

        const payload = { name: form.name.trim() };
        if (form.alias.trim()) payload.alias = form.alias.trim();
        if (form.group_id) payload.group_id = Number(form.group_id);
        if (form.traffic_source_id) payload.traffic_source_id = Number(form.traffic_source_id);
        if (form.domain_id) payload.domain_id = Number(form.domain_id);

        try {
            if (editingId) {
                await campaignsApi.update(editingId, payload);
            } else {
                await campaignsApi.create(payload);
            }
            setIsModalOpen(false);
            await loadData(offset);
        } catch (e) {
            setError(e.message);
        } finally {
            setSaving(false);
        }
    };

    const handleToggleState = async (camp) => {
        const isActive = camp.state === 'active';
        try {
            if (isActive) {
                await campaignsApi.disable(camp.id);
            } else {
                await campaignsApi.enable(camp.id);
            }
            await loadData(offset);
        } catch (e) {
            setError(e.message);
        }
    };

    const [syncing, setSyncing] = useState(false);

    const handleSync = async () => {
        setSyncing(true);
        setError('');
        try {
            await campaignsApi.sync();
            setOffset(0);
            await loadData(0);
        } catch (e) {
            setError(e.message);
        } finally {
            setSyncing(false);
        }
    };

    const handleDelete = async (camp) => {
        if (!window.confirm(`Удалить кампанию «${camp.name}» вместе с потоками?`)) return;
        try {
            await campaignsApi.remove(camp.id);
            await loadData(offset);
        } catch (e) {
            setError(e.message);
        }
    };

    const findName = (list, id) => list.find((item) => item.id === id)?.name || (id ? `#${id}` : '—');

    return (
        <div className="container">
            <div className="header">
                <div>
                    <h1>Кампании Keitaro</h1>
                    <div className="subtitle">Управление рекламными кампаниями и статусами</div>
                </div>
                <div style={{ display: 'flex', gap: 10 }}>
                    <button className="btn" onClick={handleSync} disabled={syncing}>
                        {syncing ? 'Импорт...' : '↻ Импорт из Keitaro'}
                    </button>
                    <button className="btn btn-primary" onClick={openCreateModal}>
                        + Создать кампанию
                    </button>
                </div>
            </div>

            {error && <div className="alert-error">{error}</div>}

            <div className="card">
                <table>
                    <thead>
                    <tr>
                        <th>ID</th>
                        <th>Название / Алиас</th>
                        <th>Группа</th>
                        <th>Источник</th>
                        <th>Домен</th>
                        <th>Статус</th>
                        <th style={{ textAlign: 'right' }}>Действия</th>
                    </tr>
                    </thead>
                    <tbody>
                    {loading ? (
                        <tr>
                            <td colSpan="7" style={{ textAlign: 'center', padding: '32px', color: '#64748b' }}>
                                Загрузка кампаний...
                            </td>
                        </tr>
                    ) : campaigns.length === 0 ? (
                        <tr>
                            <td colSpan="7" style={{ textAlign: 'center', padding: '32px', color: '#64748b' }}>
                                Кампаний пока нет
                            </td>
                        </tr>
                    ) : (
                        campaigns.map((camp) => {
                            const isActive = camp.state === 'active';
                            return (
                                <tr key={camp.id}>
                                    <td>#{camp.id}</td>
                                    <td>
                                        <div style={{ fontWeight: 600 }}>{camp.name}</div>
                                        <div style={{ fontSize: 12, color: '#64748b' }}>{camp.alias || '—'}</div>
                                    </td>
                                    <td>{findName(refs.groups, camp.group_id)}</td>
                                    <td>{findName(refs.traffic_sources, camp.traffic_source_id)}</td>
                                    <td>{findName(refs.domains, camp.domain_id)}</td>
                                    <td>
                      <span className={`badge ${isActive ? 'badge-active' : 'badge-disabled'}`}>
                        {isActive ? 'Активна' : 'Выключена'}
                      </span>
                                    </td>
                                    <td>
                                        <div className="actions">
                                            <button className="btn btn-sm" onClick={() => handleToggleState(camp)}>
                                                {isActive ? 'Выкл' : 'Вкл'}
                                            </button>
                                            <button className="btn btn-sm" onClick={() => openEditModal(camp)}>
                                                Изменить
                                            </button>
                                            <button className="btn btn-sm btn-danger" onClick={() => handleDelete(camp)}>
                                                Удалить
                                            </button>
                                        </div>
                                    </td>
                                </tr>
                            );
                        })
                    )}
                    </tbody>
                </table>
            </div>

            {/* Пагинация */}
            <div style={{ display: 'flex', justifyContent: 'space-between', marginTop: 16 }}>
                <button
                    className="btn btn-sm"
                    disabled={offset === 0 || loading}
                    onClick={() => setOffset(Math.max(0, offset - limit))}
                >
                    ← Назад
                </button>
                <span className="subtitle">Показано с {offset + 1} по {offset + campaigns.length}</span>
                <button
                    className="btn btn-sm"
                    disabled={campaigns.length < limit || loading}
                    onClick={() => setOffset(offset + limit)}
                >
                    Вперёд →
                </button>
            </div>

            {/* Модальное окно создания / редактирования */}
            {isModalOpen && (
                <div className="modal-backdrop" onClick={() => setIsModalOpen(false)}>
                    <div className="modal" onClick={(e) => e.stopPropagation()}>
                        <h2>{editingId ? `Редактировать кампанию #${editingId}` : 'Новая кампания'}</h2>
                        <form onSubmit={handleSubmit}>
                            <div className="form-group">
                                <label>Название кампании *</label>
                                <input
                                    className="form-control"
                                    required
                                    placeholder="test_pasenko_campaign1"
                                    value={form.name}
                                    onChange={(e) => setForm({ ...form, name: e.target.value })}
                                />
                            </div>

                            <div className="form-group">
                                <label>Алиас (необязательно)</label>
                                <input
                                    className="form-control"
                                    placeholder="Оставьте пустым для автогенерации"
                                    value={form.alias}
                                    onChange={(e) => setForm({ ...form, alias: e.target.value })}
                                />
                            </div>

                            <div className="form-group">
                                <label>Группа кампаний</label>
                                <select
                                    className="form-control"
                                    value={form.group_id}
                                    onChange={(e) => setForm({ ...form, group_id: e.target.value })}
                                >
                                    <option value="">— Не выбрана —</option>
                                    {refs.groups.map((g) => (
                                        <option key={g.id} value={g.id}>{g.name}</option>
                                    ))}
                                </select>
                            </div>

                            <div className="form-group">
                                <label>Источник трафика</label>
                                <select
                                    className="form-control"
                                    value={form.traffic_source_id}
                                    onChange={(e) => setForm({ ...form, traffic_source_id: e.target.value })}
                                >
                                    <option value="">— Не выбран —</option>
                                    {refs.traffic_sources.map((s) => (
                                        <option key={s.id} value={s.id}>{s.name}</option>
                                    ))}
                                </select>
                            </div>

                            <div className="form-group">
                                <label>Домен</label>
                                <select
                                    className="form-control"
                                    value={form.domain_id}
                                    onChange={(e) => setForm({ ...form, domain_id: e.target.value })}
                                >
                                    <option value="">— Не выбран —</option>
                                    {refs.domains.map((d) => (
                                        <option key={d.id} value={d.id}>{d.name}</option>
                                    ))}
                                </select>
                            </div>

                            <div className="modal-footer">
                                <button type="button" className="btn" onClick={() => setIsModalOpen(false)}>
                                    Отмена
                                </button>
                                <button type="submit" className="btn btn-primary" disabled={saving}>
                                    {saving ? 'Сохранение...' : 'Сохранить'}
                                </button>
                            </div>
                        </form>
                    </div>
                </div>
            )}
        </div>
    );
}
