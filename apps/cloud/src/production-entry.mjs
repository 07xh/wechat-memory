import legacy from './index.js';
import {createUnifiedEntry} from './shared-oauth/entry.mjs';
const origin='https://wechat.0701000.xyz';
const api=(request,env,ctx)=>{
  if(new URL(request.url).pathname!=='/mcp'||!env.MCP_API_TOKEN)return new Response('Not configured',{status:503});
  const headers=new Headers(request.headers);
  headers.set('authorization','Bearer '+env.MCP_API_TOKEN);
  return legacy.fetch(new Request(request,{headers}),env,ctx);
};
export default createUnifiedEntry({
  cfg:{origin,scope:'wechat:read',title:'微信记忆',
    description:'仅使用现有授权群及设备允许的只读查询能力。不会授予管理、写任务或发送消息权限。',
    owner:'wechat-owner',kv:'UNIFIED_OAUTH_KV',hash:'MCP_PAIR_SHA256',until:'MCP_PAIR_UNTIL',token:'MCP_API_TOKEN'},
  legacy,api
});
