"""Experimental exact list hash; caller must own immutable inputs in replay scope."""
import hashlib
import json
from weakref import ref
from beta_engine.domain.replay_scope import active_memo
from beta_engine.domain.players.calendar_native_health_transition import CalendarNativeHealthTransitionState
from beta_engine.domain.players.calendar_health import CalendarHealthState
from beta_engine.domain.players.calendar_initial_health import CalendarInitialHealthState

_MAX_HEALTH_PREFIX_STATES = 512
_KEY = 'experiment_03_health_history_prefix'
_TYPES = (CalendarInitialHealthState, CalendarHealthState, CalendarNativeHealthTransitionState)

def _append(state, history, start):
    for i in range(start,len(history)):
        if i:
            state.update(b',')
        state.update(json.dumps(history[i].model_dump(mode='json'),sort_keys=True,separators=(',',':'),ensure_ascii=False).encode())

def _finish(state):
    state = state.copy()
    state.update(b']')
    return state.hexdigest()

def streaming(history):
    state = hashlib.sha256(b'[')
    _append(state,history,0)
    return _finish(state)

def prefix(history):
    memo = active_memo()
    if memo is None:
        return streaming(history)
    if (type(history) is not tuple or len(history)>_MAX_HEALTH_PREFIX_STATES
        or any(type(h) not in _TYPES for h in history)):
        memo.pop(_KEY,None)
        return streaming(history)
    previous=memo.get(_KEY)
    if previous is not None:
        refs,state=previous
        n=len(refs)
        if n<=len(history) and all(r() is h for r,h in zip(refs,history)):
            state=state.copy()
            _append(state,history,n)
            memo[_KEY]=(refs+tuple(ref(h) for h in history[n:]),state)
            return _finish(state)
    state=hashlib.sha256(b'[')
    _append(state,history,0)
    memo[_KEY]=(tuple(ref(h) for h in history),state)
    return _finish(state)
