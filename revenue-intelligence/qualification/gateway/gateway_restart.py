"""Actual local workerd restart probe; synthetic fixtures only, never deployed."""
import sys, sqlite3
from contextlib import closing
from gateway_cases import GatewayRoutes, cli, export_state

def main(mode):
    GatewayRoutes.setUpClass()
    t=GatewayRoutes()
    # Deliberately bypass GatewayRoutes.setUp: read phase must NOT seed either DO.
    cli.RuntimeCLI.setUp(t)
    try:
        c,r=cli.fixture()
        s={'buyer':c['buyer_id'],'project':c['project_id']}
        if mode=='write':
            with closing(sqlite3.connect(t.db)) as db:
                t.body=export_state(db,t.stream,t.pin)
            t.seed()
            r['G07']['data']['opt_out']=True
            t.assertEqual(t.accepted('qualify',s,{'candidate':c,'registry':r},2)['decision'],'REJECTED')
            print('PRE_RESTART_SUPPRESSION_COMMITTED')
        elif mode=='read':
            t.assertEqual(t.invoke('qualify',s,{'candidate':c,'registry':r},3)[1]['reason'],'PERSISTED_CONTACT_SUPPRESSION')
            t.assertEqual(t.invoke('dedupe',{'buyer':'b','project':'p'},t.contact(),1)[1]['reason'],'ROLLBACK_OR_EQUIVOCATION')
            t.assertEqual(t.accepted('dedupe',{'buyer':'b','project':'p'},t.contact(),4)['decision'],'CLEAR_LOCAL_ONLY')
            print('POST_RESTART_SUPPRESSION_REPLAY_AND_FRESH_REQUEST_PASS')
        else:
            raise ValueError('unknown mode')
    finally:
        t.doCleanups()

if __name__=='__main__':
    main(sys.argv[1])
