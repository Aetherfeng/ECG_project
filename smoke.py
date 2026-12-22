"""Offline smoke test with synthetic signals. Pass upstream repo and trusted 12-lead checkpoint."""
import sys,torch
sys.path.insert(0,sys.argv[1])
from net1d import Net1D
import numpy as np
torch.serialization.add_safe_globals([(np.core.multiarray.scalar,'numpy.core.multiarray.scalar'),np.dtype,type(np.dtype('float64')),type(np.dtype('float32')),type(np.dtype('int64'))])
state=torch.load(sys.argv[2],map_location='cpu',weights_only=True)['state_dict']
device=sys.argv[3] if len(sys.argv)>3 else 'cpu'
m=Net1D(in_channels=12,base_filters=64,ratio=1,filter_list=[64,160,160,400,400,1024,1024],m_blocks_list=[2,2,2,3,3,4,4],kernel_size=16,stride=2,groups_width=16,verbose=False,use_bn=False,use_do=False,n_classes=state['dense.weight'].shape[0])
m.load_state_dict(state,strict=True)
m.return_features=True
m.eval().to(device)
with torch.no_grad():
    y,z=m(torch.randn(2,12,5000,device=device))
    assert torch.isfinite(y).all() and torch.isfinite(z).all()
    print(device,y.shape,z.shape)


