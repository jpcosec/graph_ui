// Pantalla Board: columnas del ciclo de vida sobre GET /api/view/board, con FilterBar.
import {useState} from 'react';
import {Card} from '@astryxdesign/core/Card';
import {HStack, VStack} from '@astryxdesign/core/Stack';
import {Text} from '@astryxdesign/core/Text';
import {Badge} from '@astryxdesign/core/Badge';
import {Button} from '@astryxdesign/core/Button';
import {useView, type Board, type Card as TaskCard} from '../api';
import {filterCards, tagOptions} from '../filter';
import {Loading, NODE_LABEL, Page} from './shared';

function FilterBar({cards, active, setActive}: {cards: TaskCard[]; active: string[]; setActive: (tags: string[]) => void}) {
  const toggle = (tag: string) => setActive(active.includes(tag) ? active.filter(t => t !== tag) : [...active, tag]);
  return (
    <Card padding={3}>
      <HStack gap={2} vAlign="center" wrap="wrap">
        <Text weight="semibold">Filtrar por tags, owner o host</Text>
        {tagOptions(cards).map(tag => (
          <Button key={tag} size="sm" label={tag} variant={active.includes(tag) ? 'primary' : 'secondary'} onClick={() => toggle(tag)} />
        ))}
        <span style={{flex: 1}} />
        {active.length > 0 && <Button size="sm" label="Limpiar" variant="secondary" onClick={() => setActive([])} />}
      </HStack>
    </Card>
  );
}

function TaskCardView({card, onOpen}: {card: TaskCard; onOpen: () => void}) {
  const tags = card.tags ?? [];
  const owner = card.owner ?? tags.find(tag => tag.startsWith('owner:'))?.slice('owner:'.length);
  const host = card.host ?? tags.find(tag => tag.startsWith('host:'))?.slice('host:'.length);
  return (
    <Card padding={3}>
      <VStack gap={2}>
        <Text weight="semibold">{card.title}</Text>
        <HStack gap={2} wrap="wrap">
          <Badge label={card.task_type} variant="neutral" />
          <Badge label={card.status} variant="neutral" />
          <Badge label={`compuerta ${card.gates_holding}/${card.gates_total}`} variant={card.gates_holding > 0 ? 'success' : 'warning'} />
          {owner && <Badge label={`owner:${owner}`} variant="neutral" />}
          {host && <Badge label={`host:${host}`} variant="neutral" />}
          {tags.filter(tag => !tag.startsWith('owner:') && !tag.startsWith('host:')).map(tag => (
            <Badge key={tag} label={tag} variant="neutral" />
          ))}
        </HStack>
        <HStack gap={2}>
          <span style={{flex: 1}} />
          <Button size="sm" label="Abrir" variant="secondary" onClick={onOpen} />
        </HStack>
      </VStack>
    </Card>
  );
}

export function BoardView({open}: {open: (id: string) => void}) {
  const state = useView<Board>('board');
  const [active, setActive] = useState<string[]>([]);
  return (
    <Page title="Board" hint="Kanban Board · una columna por nodo del ciclo de vida" actions={<Button label="Nueva tarea" isDisabled />}>
      <Loading state={state}>
        {board => {
          const cards = board.columns.flatMap(column => column.tasks);
          const visible = (card: TaskCard) => filterCards([card], active).length > 0;
          return (
            <VStack gap={4}>
              <HStack gap={3}>
                <Badge label={`${board.counts.tasks} tareas`} variant="neutral" />
                <Badge label={`compuertas ${board.counts.gates_holding}/${board.counts.gates_total}`} variant="neutral" />
                {board.errors.length > 0 && <Badge label={`${board.errors.length} errores`} variant="error" />}
              </HStack>
              <FilterBar cards={cards} active={active} setActive={setActive} />
              <HStack gap={4} vAlign="start">
                {board.columns.map(column => (
                  <VStack key={column.node} gap={3} width={320}>
                    <HStack gap={2} vAlign="center">
                      <Text weight="semibold">{NODE_LABEL[column.node] ?? column.node}</Text>
                      <Badge label={String(column.count)} variant="neutral" />
                    </HStack>
                    {column.tasks.filter(visible).map(card => (
                      <TaskCardView key={card.id} card={card} onOpen={() => open(card.id)} />
                    ))}
                  </VStack>
                ))}
              </HStack>
            </VStack>
          );
        }}
      </Loading>
    </Page>
  );
}
