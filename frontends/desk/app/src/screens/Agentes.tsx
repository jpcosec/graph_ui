// Pantalla Agentes: workers vivos en Herdr y últimas corridas del índice
// (GET /api/view/agents). Equivale a la pantalla agents del shell vanilla:
// si Herdr no responde se muestra su causa (workers=null + workers_error).
import {Card} from '@astryxdesign/core/Card';
import {HStack, VStack} from '@astryxdesign/core/Stack';
import {Text} from '@astryxdesign/core/Text';
import {Badge} from '@astryxdesign/core/Badge';
import {Button} from '@astryxdesign/core/Button';
import {useView, type Agents} from '../api';
import {shortCommit, viewSuffix} from '../actions';
import type {ScreenProps} from './Board';
import {Loading, Page, Section} from './shared';

export function AgentesView({open, desk, refreshKey}: {open?: (id: string) => void} & ScreenProps) {
  const state = useView<Agents>(viewSuffix('agents', {desk, refresh: refreshKey}));
  return (
    <Page title="Agentes" hint="Workers vivos en Herdr (toda la máquina) y las últimas corridas del índice runs/subagents/index.jsonl">
      <Loading state={state}>
        {agents => (
          <VStack gap={4}>
            <HStack gap={3}>
              <Badge label={`workers vivos: ${agents.live_workers === null ? 'no disponible' : agents.live_workers}`} variant={agents.live_workers === null ? 'error' : 'neutral'} />
              <Badge label={`corridas en el índice: ${agents.runs_total}`} variant="neutral" />
              <Badge label={`mostradas: ${agents.runs.length} (últimas ${agents.runs_limit})`} variant="neutral" />
            </HStack>
            {agents.errors.filter(e => e.reference !== 'runtime workers').map(e => (
              <Text key={e.reference} size="sm" color="secondary">{e.reference}: {e.cause}</Text>
            ))}
            <Section title={agents.workers === null ? 'Workers (herdr no disponible)' : `Workers (${agents.workers.length} vivos)`}>
              {agents.workers === null ? (
                <Text color="secondary">Herdr no está disponible: {agents.workers_error || 'sin causa'}</Text>
              ) : agents.workers.length === 0 ? (
                <Text color="secondary">Herdr responde, pero no hay workers vivos.</Text>
              ) : (
                <VStack gap={2}>
                  {agents.workers.map(w => (
                    <Card key={w.pane} padding={3}>
                      <VStack gap={1}>
                        <HStack gap={2} wrap="wrap">
                          <Text weight="semibold" style={{fontFamily: 'monospace'}}>{w.pane}</Text>
                          <Badge label={w.kind} variant="neutral" />
                          <Badge label={w.status || '—'} variant={w.status === 'working' ? 'success' : 'neutral'} />
                          <Text size="sm">{w.name}</Text>
                        </HStack>
                        <Text size="sm" color="secondary" style={{fontFamily: 'monospace', wordBreak: 'break-all'}}>{w.cwd} · {w.title}</Text>
                      </VStack>
                    </Card>
                  ))}
                </VStack>
              )}
            </Section>
            <Section title={`Corridas (últimas ${agents.runs.length} de ${agents.runs_total})`}>
              {agents.runs.length === 0 ? (
                <Text color="secondary">{agents.runs_total ? 'Sin corridas en el rango pedido.' : 'El índice de corridas está vacío o no existe.'}</Text>
              ) : (
                <VStack gap={2}>
                  {agents.runs.map(run => (
                    <Card key={`${run.task_id}-${run.run_id}`} padding={3}>
                      <HStack gap={2} vAlign="center" wrap="wrap">
                        <Text weight="semibold" style={{fontFamily: 'monospace'}}>{run.task_id || '—'}</Text>
                        <Badge label={run.mode || '—'} variant="neutral" />
                        <Text size="sm" color="secondary" style={{fontFamily: 'monospace'}}>{run.run_dir || '—'} · commit {shortCommit(run.commit)} · {run.run_id || '—'}</Text>
                        <span style={{flex: 1}} />
                        {open && run.on_board && run.task_id && (
                          <Button size="sm" label="Abrir tarea" variant="secondary" onClick={() => open(run.task_id)} />
                        )}
                      </HStack>
                    </Card>
                  ))}
                </VStack>
              )}
            </Section>
          </VStack>
        )}
      </Loading>
    </Page>
  );
}
