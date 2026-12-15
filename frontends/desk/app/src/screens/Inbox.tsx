// Pantalla Inbox: notas de GET /api/view/inbox y las escrituras que serve.py
// delega a deskops — Reconocer (POST /api/inbox/ack) y Pasar al drawer
// (POST /api/inbox/promote), ambas con guarda revision (sha256 de la nota).
import {useState} from 'react';
import {Card} from '@astryxdesign/core/Card';
import {HStack, VStack} from '@astryxdesign/core/Stack';
import {Heading, Text} from '@astryxdesign/core/Text';
import {Badge} from '@astryxdesign/core/Badge';
import {Button} from '@astryxdesign/core/Button';
import {Divider} from '@astryxdesign/core/Divider';
import {SegmentedControl, SegmentedControlItem} from '@astryxdesign/core/SegmentedControl';
import {postJson, useView, type Note} from '../api';
import {canAck, canPromote, formatActionError, inboxBody} from '../actions';
import {ActionStatus, Loading, Page, Prose} from './shared';

type Status = {kind: 'pending' | 'ok' | 'error'; message: string} | null;
type Action = 'ack' | 'promote';

export function InboxView() {
  const state = useView<{notes: Note[]; count: number; open: number}>('inbox');
  const [onlyOpen, setOnlyOpen] = useState(true);
  const [selected, setSelected] = useState<string | null>(null);
  const [status, setStatus] = useState<Status>(null);

  const act = async (action: Action, note: Note) => {
    setStatus({kind: 'pending', message: action === 'ack' ? 'Reconociendo…' : 'Pasando al drawer…'});
    const {status: code, body} = await postJson(`/api/inbox/${action}`, inboxBody(note.id, note.revision ?? ''));
    if (code === 200) {
      const output = (body as {output?: string} | null)?.output ?? '';
      setStatus({
        kind: 'ok',
        message: action === 'ack' ? 'Nota reconocida con deskops message ack.' : `Pasada al drawer con deskops promote inbox-to-drawer-task. ${output}`.trim(),
      });
      state.reload();
      return;
    }
    setStatus({kind: 'error', message: formatActionError(code, body)});
  };

  return (
    <Page
      title="Inbox"
      hint="Inbox Table · notas entrantes de otros repos"
      actions={
        <SegmentedControl value={onlyOpen ? 'open' : 'all'} onChange={(v: string) => setOnlyOpen(v === 'open')} label="Notas">
          <SegmentedControlItem value="open" label="Abiertas" />
          <SegmentedControlItem value="all" label="Todas" />
        </SegmentedControl>
      }>
      <Loading state={state}>
        {inbox => {
          const notes = inbox.notes.filter(n => !onlyOpen || !n.acknowledged);
          const note = inbox.notes.find(n => n.id === selected);
          return (
            <VStack gap={4}>
              <ActionStatus status={status} />
              <HStack gap={5} vAlign="start">
                <VStack gap={2} width="40%">
                  <Text color="secondary">{inbox.open} abiertas de {inbox.count}</Text>
                  {notes.map(n => (
                    <Card key={n.id} padding={3}>
                      <VStack gap={1}>
                        <HStack gap={2}>
                          <Badge label={n.kind} variant="neutral" />
                          <Text size="sm" color="secondary">{n.sender} · {n.date?.slice(0, 10)}</Text>
                        </HStack>
                        <Text weight="semibold">{n.title}</Text>
                        <HStack gap={2}>
                          <span style={{flex: 1}} />
                          <Button size="sm" label="Leer" variant="secondary" onClick={() => { setSelected(n.id); setStatus(null); }} />
                        </HStack>
                      </VStack>
                    </Card>
                  ))}
                </VStack>
                <Card padding={4} width="60%">
                  {note ? (
                    <VStack gap={3}>
                      <Heading level={3}>{note.title}</Heading>
                      <Text color="secondary" size="sm">{note.sender} → {note.kind} · {note.status}</Text>
                      <Divider />
                      <Prose text={note.body} />
                      {note.acknowledged && (
                        <Text color="secondary" size="sm">
                          Ya reconocida{note.acknowledged_by ? ` por ${note.acknowledged_by}` : ''}{note.acknowledged_at ? ` el ${note.acknowledged_at}` : ''}.
                        </Text>
                      )}
                      <HStack gap={2}>
                        <Button
                          label="Pasar al drawer"
                          isDisabled={!canPromote(note) || status?.kind === 'pending'}
                          onClick={() => void act('promote', note)}
                        />
                        <Button
                          label="Reconocer"
                          variant="secondary"
                          isDisabled={!canAck(note) || status?.kind === 'pending'}
                          onClick={() => void act('ack', note)}
                        />
                      </HStack>
                    </VStack>
                  ) : (
                    <Text color="secondary">Elige una nota.</Text>
                  )}
                </Card>
              </HStack>
            </VStack>
          );
        }}
      </Loading>
    </Page>
  );
}
