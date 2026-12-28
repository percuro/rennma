import { describe, expect, it } from 'vitest';
import { notificationOptions, parsePayload } from './notification';

describe('parsePayload', () => {
  it('takes what the server sends', () => {
    const sent = { title: 'Morgenbilanz', body: 'Sieh nach, was heute passt.', tag: 'balance', url: '/' };
    expect(parsePayload(JSON.stringify(sent))).toEqual(sent);
  });

  it('shows something in any case', () => {
    const bare = { title: 'rennma', body: '', tag: 'balance', url: '/' };
    for (const raw of [undefined, null, '', 'not json', 'null', '[]', '7', '{"title":3,"body":null}']) {
      expect(parsePayload(raw)).toEqual(bare);
    }
  });

  it('never leads out of the app', () => {
    for (const url of ['https://example.org', '//example.org', '/\\example.org', 'javascript:alert(1)']) {
      expect(parsePayload(JSON.stringify({ url })).url).toBe('/');
    }
    expect(parsePayload('{"url":"/plan"}').url).toBe('/plan');
  });
});

it('a new one takes the place of the one before', () => {
  const options = notificationOptions(parsePayload('{"tag":"balance"}'));
  expect(options).toMatchObject({ tag: 'balance', icon: '/icon-192.png', badge: '/badge-96.png' });
});
