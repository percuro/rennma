import { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { useMutation } from '@tanstack/react-query';
import { useMeta } from '../hooks/useMeta';
import { useSession } from '../hooks/useSession';
import { useT } from '../i18n';
import { apiFetch, errorText } from '../lib/api';
import { connectBody, connectRequest, declinedUrl, dropConnectRequest, type ConnectRequest } from '../lib/connect';
import { Loading } from '../components/Status';

/**
 * The household's overview (vorzimma) asks to act for the person here: says in words what it may
 * do, and hands it a one-time code when they agree (connect_service in the backend).
 *
 * Who agreed on JoinConnectPage a moment ago, and got their account there, is not asked a second
 * time. A link that comes along (`invite`) is for a new account; whoever is signed in has one.
 */
export function ConnectPage() {
  const t = useT();
  const c = t.connect;
  const meta = useMeta();
  const me = useSession();
  const [request] = useState(connectRequest);
  const confirm = useMutation({
    mutationFn: (asked: ConnectRequest) =>
      apiFetch<{ redirect_to: string }>('/v1/connect', { method: 'POST', body: JSON.stringify(connectBody(asked)) }),
    onSuccess: ({ redirect_to }) => {
      dropConnectRequest();
      window.location.replace(redirect_to);
    },
  });
  const { mutate } = confirm;
  const agreed = useRef(!!request?.agreed);
  useEffect(() => {
    if (!agreed.current || !request) return;
    agreed.current = false;
    mutate(request);
  }, [mutate, request]);

  if (meta.isPending) return <Loading />;
  const home = meta.data?.vorzimma_url;
  const asked = request?.scopes.filter((scope) => scope in c.may && (scope !== 'invite' || me.role === 'admin')) ?? [];
  if (!home || !request || !asked.length) {
    return (
      <>
        <h1>{c.title}</h1>
        <p>{home ? c.startThere : c.off}</p>
        {home ? <a className="button primary" href={home}>{c.open}</a> : <Link className="button" to="/">{t.app.toStart}</Link>}
      </>
    );
  }
  if (request.agreed && !confirm.isError) return <p role="status">{c.connecting}</p>;
  const decline = () => {
    dropConnectRequest();
    window.location.replace(declinedUrl(home, request.state));
  };
  return (
    <>
      <h1>{c.title}</h1>
      <div className="card form">
        <p className="m-0">{c.intro(new URL(home).host)}</p>
        <ul className="m-0">{asked.map((scope) => <li key={scope}>{c.may[scope]}</li>)}</ul>
        <p className="subtle small m-0">{c.notMore}</p>
        {confirm.isError && <p className="error m-0" role="alert">{errorText(confirm.error)}</p>}
        <div className="button-row">
          <button type="button" className="button primary" onClick={() => mutate({ ...request, scopes: asked })} disabled={confirm.isPending || confirm.isSuccess}>
            {c.confirm}
          </button>
          <button type="button" className="button quiet" onClick={decline} disabled={confirm.isPending}>{t.common.cancel}</button>
        </div>
      </div>
    </>
  );
}
