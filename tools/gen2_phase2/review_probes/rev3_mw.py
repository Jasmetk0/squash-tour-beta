import os, sys, time, threading, signal, multiprocessing
from beta_engine.experiment_gen2 import match_workers as W, inspection_budget as I
from beta_engine.experiment_gen2.graph_codec import graph_codec
from beta_engine.domain.matches.models import MatchResult
from tests.experiment_gen2.test_gen2_match_workers import _tasks,_wait,_slot,_collect
def deaf(c):
    c.send_bytes(W._READY+W._signature(graph_codec(MatchResult))); time.sleep(600)
def partial_greet(c):
    os.write(c.fileno(), (40).to_bytes(4,"big")+b"rea"); time.sleep(600)
if __name__=="__main__":
    import logging; logging.basicConfig(level=logging.WARNING)
    import pickle
    tasks=_tasks(8); exp=[W._play(*t) for t in tasks]
    print("signature",len(W._signature(graph_codec(MatchResult))),"request bytes",[len(pickle.dumps(t,5)) for t in tasks][:3],"answer",len(W._packed(graph_codec(MatchResult),exp[0])))
    serve=W._serve
    # 1 child that never reads: big requests
    W._serve=deaf; W.TRANSFER_SECONDS=1.0; W.MATCH_SECONDS=3
    p=W.MatchWorkers(2,W._settings()); _wait(p); p._listen(answers=False)
    c=p.children[0]; t=time.time(); big=(b"x"*50_000_000,)
    turn=W._Turn([big])
    try: c.request(turn,0); print("sent?")
    except OSError as e: print("big request to deaf child:",type(e).__name__,round(time.time()-t,2))
    t=time.time(); r=p.results(tasks); print("deaf pool equal",r==exp,round(time.time()-t,1),len(p.children)); p.close()
    # 2 timer fires right after every transfer, real children
    W._serve=serve; W.TRANSFER_SECONDS=10
    for delay in (0,0.0001,0.0003,0.001):
        W.TRANSFER_SECONDS=delay; bad=0; hooks=[]; threading.excepthook=lambda a:hooks.append(repr(a.exc_value))
        for _ in range(6):
            p=W.MatchWorkers(3,W._settings()); _wait(p); r=p.results(tasks); bad+=r!=exp; p.close()
        print("timer",delay,"wrong",bad,"thread errors",hooks[:2])
    W.TRANSFER_SECONDS=10
    # 3 no thread can start
    p=W.MatchWorkers(2,W._settings()); _wait(p); p._listen(answers=False)
    real=threading.Thread.start
    def no(self):
        if isinstance(self,threading.Timer): raise RuntimeError("can't start new thread")
        return real(self)
    threading.Thread.start=no
    try: print("no thread:",p.results(tasks)==exp)
    except BaseException as e: print("no thread -> step fails:",repr(e))
    threading.Thread.start=real; print("children left",len(p.children)); p.close()
    # 4 reserve counts other known helpers as growth of the parent
    I._available=lambda:1400*1024*1024; I._cpu_budget=lambda:4; I.resident_mib=lambda:1600
    print("alone",W._count()); q=multiprocessing.get_context("spawn").Process(target=time.sleep,args=(20,)); q.start(); I.register_helper(q,640)
    print("beside finals child",W._count(), "held",I.held_mib()); q.kill()
    # 5 partial greeting
    if "greet" in sys.argv:
        W._serve=partial_greet; W.TRANSFER_SECONDS=1
        p=W.MatchWorkers(2,W._settings()); _wait(p)
        for c in p.children: threading.Timer(8,c.process.kill).start()
        t=time.time(); print("partial greeting equal",p.results(tasks)==exp,"blocked",round(time.time()-t,1)); p.close()
