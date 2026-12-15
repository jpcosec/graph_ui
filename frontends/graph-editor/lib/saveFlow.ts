import {assign, fromPromise, setup} from 'xstate';

/**
 * Máquina de guardado común del editor (contrato de editores, punto 3):
 * borrador → propone → aplica → deshace. Adaptada de la prueba de sldb
 * `surface/dev/astryx-probe/lib/saveFlow.ts` (editing→validating→saved),
 * con el puerto de cambios que expone `sldb serve` por HTTP
 * (`POST /changes/propose|apply|undo`): la máquina NO habla HTTP ni conoce
 * fetch; recibe por input un `ChangesPort` (el adaptador real es
 * `createSldbChangesPort` de `./sldb-client`) y espera su veredicto.
 *
 * Estados: idle, borrador, proponiendo, propuesto, aplicando, aplicado,
 * rechazado (con motivo en `context.reason`), conflicto y deshaciendo.
 * Sin gestos todavía: quien monte el editor traducirá sus gestos a eventos
 * CHANGE/PROPOSE/APPLY/UNDO/CANCEL/RETRY. Sin DOM ni React: corre en node.
 */

/** Veredicto que el puerto devuelve por cada operación. */
export interface ChangeVerdict {
  status: 'accepted' | 'rejected' | 'conflict';
  /** Motivo del rechazo o del conflicto, si lo hay. */
  reason?: string;
  /** Versión que sldb asigna/espera tras la operación, si la hay. */
  version?: string;
  /** Id de la propuesta aceptada: es el que `apply` recibe después. */
  proposalId?: string;
}

/**
 * Puerto de cambios hacia sldb (adaptador real: `createSldbChangesPort`
 * de `./sldb-client`, sobre el cliente de `@sldb/surface-core`).
 * `propose` no escribe: solo
 * pide veredicto sobre unos cambios; `apply` escribe la propuesta
 * aceptada; `undo` revierte lo aplicado.
 */
export interface ChangesPort {
  propose(changes: unknown): Promise<ChangeVerdict>;
  apply(proposalId: string): Promise<ChangeVerdict>;
  undo(id: string): Promise<ChangeVerdict>;
}

export interface SaveFlowContext {
  changesPort: ChangesPort;
  /** Cambios del borrador pendiente (alias: `draft`). */
  changes: unknown;
  /** Alias de `changes`, como en la máquina de la prueba. */
  draft: unknown;
  /** Últimos cambios aplicados (alias: `savedChanges`), si los hay. */
  appliedChanges: unknown;
  savedChanges: unknown;
  /** Propuesta aceptada en espera de `apply` (o su versión si no trae id). */
  proposalId: string | null;
  /** Id de lo aplicado, el que `undo` revierte. */
  appliedId: string | null;
  version: string | null;
  /** Motivo del último rechazo o conflicto. */
  reason: string | null;
}

export type SaveFlowEvent =
  | {type: 'CHANGE'; changes: unknown}
  | {type: 'PROPOSE'}
  | {type: 'SAVE'}
  | {type: 'APPLY'}
  | {type: 'UNDO'}
  | {type: 'CANCEL'}
  | {type: 'RETRY'};

export interface SaveFlowInput {
  changesPort: ChangesPort;
  /** Alias de `changesPort`. */
  port?: ChangesPort;
  /** Cambios iniciales del borrador (sin propuesta ni guardado). */
  changes?: unknown;
  draft?: unknown;
  initialChanges?: unknown;
}

const proposalIdOf = (verdict: ChangeVerdict): string | null =>
  verdict.proposalId ?? verdict.version ?? null;

export const saveFlow = setup({
  types: {
    context: {} as SaveFlowContext,
    events: {} as SaveFlowEvent,
    input: {} as SaveFlowInput,
  },
  actions: {
    setDraft: assign({
      changes: ({event}) => (event.type === 'CHANGE' ? event.changes : null),
      draft: ({event}) => (event.type === 'CHANGE' ? event.changes : null),
      reason: null,
      proposalId: null,
    }),
    cancelDraft: assign({
      changes: null,
      draft: null,
      reason: null,
      proposalId: null,
    }),
    rejectWithReason: assign({
      reason: ({event}) =>
        'output' in event ? ((event.output as ChangeVerdict).reason ?? 'rechazado') : 'rechazado',
    }),
    conflictWithReason: assign({
      reason: ({event}) =>
        'output' in event ? ((event.output as ChangeVerdict).reason ?? 'conflicto') : 'conflicto',
      version: ({event, context}) =>
        'output' in event
          ? ((event.output as ChangeVerdict).version ?? context.version)
          : context.version,
    }),
    failWithError: assign({
      reason: ({event}) =>
        'error' in event
          ? event.error instanceof Error
            ? event.error.message
            : String(event.error)
          : 'rechazado',
    }),
  },
  actors: {
    proposeChanges: fromPromise(
      ({input}: {input: {port: ChangesPort; changes: unknown}}) => input.port.propose(input.changes),
    ),
    applyProposal: fromPromise(
      ({input}: {input: {port: ChangesPort; proposalId: string}}) => input.port.apply(input.proposalId),
    ),
    undoApplied: fromPromise(
      ({input}: {input: {port: ChangesPort; id: string}}) => input.port.undo(input.id),
    ),
  },
}).createMachine({
  id: 'saveFlow',
  initial: 'idle',
  context: ({input}) => {
    const initial = input.changes ?? input.draft ?? input.initialChanges ?? null;
    return {
      changesPort: input.changesPort ?? input.port!,
      changes: initial,
      draft: initial,
      appliedChanges: null,
      savedChanges: null,
      proposalId: null,
      appliedId: null,
      version: null,
      reason: null,
    };
  },
  states: {
    idle: {
      on: {
        CHANGE: {target: 'borrador', actions: 'setDraft'},
        CANCEL: {actions: 'cancelDraft'},
      },
    },
    borrador: {
      on: {
        CHANGE: {actions: 'setDraft'},
        PROPOSE: 'proponiendo',
        SAVE: 'proponiendo',
        RETRY: 'proponiendo',
        CANCEL: {target: 'idle', actions: 'cancelDraft'},
      },
    },
    proponiendo: {
      invoke: {
        id: 'propose',
        src: 'proposeChanges',
        input: ({context}) => ({port: context.changesPort, changes: context.changes}),
        onDone: [
          {
            guard: ({event}) => event.output.status === 'accepted',
            target: 'propuesto',
            actions: assign({
              proposalId: ({event}) => proposalIdOf(event.output),
              version: ({event, context}) => event.output.version ?? context.version,
              reason: null,
            }),
          },
          {
            guard: ({event}) => event.output.status === 'conflict',
            target: 'conflicto',
            actions: 'conflictWithReason',
          },
          {target: 'rechazado', actions: 'rejectWithReason'},
        ],
        onError: {target: 'rechazado', actions: 'failWithError'},
      },
    },
    propuesto: {
      on: {
        APPLY: 'aplicando',
        CHANGE: {target: 'borrador', actions: 'setDraft'},
        CANCEL: {target: 'idle', actions: 'cancelDraft'},
      },
    },
    aplicando: {
      invoke: {
        id: 'apply',
        src: 'applyProposal',
        input: ({context}) => ({
          port: context.changesPort,
          proposalId: context.proposalId ?? context.version ?? '',
        }),
        onDone: [
          {
            guard: ({event}) => event.output.status === 'accepted',
            target: 'aplicado',
            actions: assign({
              appliedChanges: ({context}) => context.changes,
              savedChanges: ({context}) => context.changes,
              appliedId: ({context}) => context.proposalId,
              version: ({event, context}) => event.output.version ?? context.version,
              reason: null,
            }),
          },
          {
            guard: ({event}) => event.output.status === 'conflict',
            target: 'conflicto',
            actions: 'conflictWithReason',
          },
          {target: 'rechazado', actions: 'rejectWithReason'},
        ],
        onError: {target: 'rechazado', actions: 'failWithError'},
      },
    },
    aplicado: {
      on: {
        CHANGE: {target: 'borrador', actions: 'setDraft'},
        UNDO: 'deshaciendo',
      },
    },
    rechazado: {
      on: {
        CHANGE: {target: 'borrador', actions: 'setDraft'},
        PROPOSE: 'proponiendo',
        SAVE: 'proponiendo',
        RETRY: 'proponiendo',
        CANCEL: {target: 'idle', actions: 'cancelDraft'},
      },
    },
    conflicto: {
      on: {
        CHANGE: {target: 'borrador', actions: 'setDraft'},
        PROPOSE: 'proponiendo',
        SAVE: 'proponiendo',
        RETRY: 'proponiendo',
        CANCEL: {target: 'idle', actions: 'cancelDraft'},
      },
    },
    deshaciendo: {
      invoke: {
        id: 'undo',
        src: 'undoApplied',
        input: ({context}) => ({
          port: context.changesPort,
          id: context.appliedId ?? context.proposalId ?? context.version ?? '',
        }),
        onDone: [
          {
            guard: ({event}) => event.output.status === 'accepted',
            target: 'idle',
            actions: assign({
              changes: null,
              draft: null,
              appliedChanges: null,
              savedChanges: null,
              proposalId: null,
              appliedId: null,
              version: ({event, context}) => event.output.version ?? context.version,
              reason: null,
            }),
          },
          {
            guard: ({event}) => event.output.status === 'conflict',
            target: 'conflicto',
            actions: 'conflictWithReason',
          },
          {
            // Deshacer rechazado: lo aplicado sigue aplicado, con el motivo.
            target: 'aplicado',
            actions: 'rejectWithReason',
          },
        ],
        onError: {target: 'aplicado', actions: 'failWithError'},
      },
    },
  },
});
