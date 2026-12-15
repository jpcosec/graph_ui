// Pantalla Fases: avance del Board y de sus fases declaradas (GET /api/view/board).
import {Card} from '@astryxdesign/core/Card';
import {HStack, VStack} from '@astryxdesign/core/Stack';
import {Heading, Text} from '@astryxdesign/core/Text';
import {Badge} from '@astryxdesign/core/Badge';
import {useView, type Board} from '../api';
import {viewSuffix} from '../actions';
import type {ScreenProps} from './Board';
import {List, Loading, Page, Slot} from './shared';

export function FasesView({desk, refreshKey}: ScreenProps) {
  const state = useView<Board>(viewSuffix('board', {desk, refresh: refreshKey}));
  return (
    <Page title="Fases" hint="Project Status Dashboard · avance del Board y de sus fases">
      <Loading state={state}>
        {board => (
          <VStack gap={5}>
            <HStack gap={4}>
              {[
                ['Tareas en el Board', board.counts.tasks],
                ['Compuertas que se cumplen', `${board.counts.gates_holding}/${board.counts.gates_total}`],
                ['Fases declaradas', board.phases.length],
                ['Errores de la vista', board.errors.length],
              ].map(([label, value]) => (
                <Card key={String(label)} padding={4} width="25%">
                  <VStack gap={2}>
                    <Text color="secondary" size="sm">{label}</Text>
                    <Heading level={2}>{String(value)}</Heading>
                  </VStack>
                </Card>
              ))}
            </HStack>
            {board.phases.length === 0 ? (
              <Card padding={4}><Text color="secondary">El Board no declara fases.</Text></Card>
            ) : (
              board.phases.map(phase => (
                <Card key={phase.id} padding={4}>
                  <VStack gap={2}>
                    <HStack gap={2}>
                      <Text weight="semibold">{phase.id}</Text>
                      <Badge label={phase.complete ? 'completa' : 'abierta'} variant={phase.complete ? 'success' : 'neutral'} />
                    </HStack>
                    <List items={phase.tasks.map(t => `${t.complete ? '✓' : '·'} ${t.title}`)} />
                  </VStack>
                </Card>
              ))
            )}
            <Card padding={4}>
              <VStack gap={2}>
                <Text weight="semibold">DAG de dependencias (la vista de grafo de graph_ui va aquí)</Text>
                <Slot height={160} />
              </VStack>
            </Card>
          </VStack>
        )}
      </Loading>
    </Page>
  );
}
