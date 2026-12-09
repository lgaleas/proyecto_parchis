// frontend/src/api/http.js
/**
 * Único cliente HTTP del frontend: construcción de query params, cabeceras JSON,
 * manejo de errores de red y extracción legible del `detail` de FastAPI.
 * `signal` (AbortController) permite abortar una petición en vuelo; el aborto
 * se relanza tal cual (`name === 'AbortError'`) para que quien llama lo ignore.
 */

/**
 * Extrae el mensaje de error enviado por FastAPI (`detail` como string en 400/404/409
 * o lista de errores de validación de Pydantic en 422).
 * @param {Record<string, any>} data
 * @param {number} status
 * @returns {string}
 */
const errorMessage = (data, status) => {
    const detail = data?.detail;
    if (typeof detail === 'string' && detail.trim()) return detail;
    if (Array.isArray(detail) && detail.length) {
        return detail.map((item) => item?.msg ?? String(item)).join(' · ');
    }
    return `Error ${status}`;
};

/**
 * Añade parámetros de consulta a una URL descartando valores `undefined` o `null`.
 * @param {string} url
 * @param {Record<string, string | number | boolean | null | undefined>} [params]
 * @returns {string}
 */
const buildUrl = (url, params) => {
    if (!params) return url;
    const search = new URLSearchParams();
    for (const [key, value] of Object.entries(params)) {
        if (value !== undefined && value !== null) {
            search.set(key, String(value));
        }
    }
    const query = search.toString();
    return query ? `${url}?${query}` : url;
};

/**
 * Ejecuta una petición HTTP hacia el backend y devuelve el JSON parseado
 * (`{}` si la respuesta es 204 No Content o no tiene cuerpo).
 * @template T
 * @param {string} url
 * @param {{
 *   method?: 'GET' | 'POST' | 'PUT' | 'DELETE',
 *   params?: Record<string, string | number | boolean | null | undefined>,
 *   body?: any,
 *   signal?: AbortSignal
 * }} [options]
 * @returns {Promise<T>}
 */
export const request = async (url, { method = 'GET', params, body, signal } = {}) => {
    const hasBody = body !== undefined;
    let response;
    try {
        response = await fetch(buildUrl(url, params), {
            method,
            headers: hasBody
                ? { Accept: 'application/json', 'Content-Type': 'application/json' }
                : { Accept: 'application/json' },
            body: hasBody ? JSON.stringify(body) : undefined,
            signal,
        });
    } catch (e) {
        if (e?.name === 'AbortError') throw e;
        throw new Error('No hay conexión con el servidor');
    }

    if (response.status === 204) return /** @type {T} */ ({});

    const text = await response.text();
    let data = {};
    if (text) {
        try {
            data = JSON.parse(text);
        } catch {
            data = {};
        }
    }

    if (!response.ok) {
        throw new Error(errorMessage(data, response.status));
    }
    return /** @type {T} */ (data);
};