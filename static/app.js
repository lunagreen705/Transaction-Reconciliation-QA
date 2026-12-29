'use strict';
const $=id=>document.getElementById(id);
const names={MATCH:'符合',ORPHAN_LEDGER:'無對應訂單',MISSING_PAYMENT:'缺付款',DUPLICATE_PAYMENT:'重複付款',PAYMENT_AMOUNT_MISMATCH:'付款金額差異',MISSING_REFUND:'缺退款',UNEXPECTED_REFUND:'非預期退款',DUPLICATE_REFUND:'重複退款',REFUND_AMOUNT_MISMATCH:'退款金額差異',OVER_REFUND:'退款超過付款'};
const money=n=>(n/100).toFixed(2);
let revision=0;
async function read(url,options){const res=await fetch(url,options);const data=await res.json();if(!res.ok)throw Error(data.error||'連線失敗');return data;}
async function refresh(){
 const version=++revision;
 const params=new URLSearchParams({flag:$('flag').value||'all',q:$('q').value});
 const data=await read('/api/report?'+params);
 if(version!==revision)return;
 $('total').textContent=data.total;$('matched').textContent=data.matched;$('issues').textContent=data.total-data.matched;$('sql').textContent=data.sql_agrees?'一致':'不一致';
 const selected=$('flag').value;$('flag').replaceChildren(new Option('全部','all'));
 for(const [code,label] of Object.entries(names))$('flag').append(new Option(label+' ('+(data.counts[code]||0)+')',code));
 $('flag').value=selected||'all';$('export').href='/api/export?'+params;
 $('rows').replaceChildren();
 for(const row of data.rows){
  const tr=document.createElement('tr');
  for(const value of [row.order_id,row.status,money(row.expected_cents),money(row.payment_cents),money(row.expected_refund_cents),money(row.refund_cents),money(row.net_difference_cents),row.payment_count+'/'+row.refund_count]){
   const td=document.createElement('td');td.textContent=value;tr.append(td);
  }
  const td=document.createElement('td');
  for(const flag of row.flags){const span=document.createElement('span');span.className='badge'+(flag==='MATCH'?' match':'');span.textContent=names[flag]||flag;td.append(span);}
  tr.append(td);$('rows').append(tr);
 }
 $('results').textContent='顯示 '+data.rows.length+' 筆';
}
const showError=e=>$('message').textContent='錯誤：'+e.message;
$('flag').addEventListener('change',()=>refresh().catch(showError));
$('q').addEventListener('input',()=>refresh().catch(showError));
$('import').addEventListener('submit',async e=>{
 e.preventDefault();const button=e.target.querySelector('button');button.disabled=true;
 try{
  const orders=$('orders').files[0],ledger=$('ledger').files[0];
  if(!orders||!ledger||orders.size>2000000||ledger.size>2000000)throw Error('CSV 缺漏或超過 2 MB');
  const decoder=new TextDecoder('utf-8',{fatal:true});
  const data=await read('/api/import',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({orders:decoder.decode(await orders.arrayBuffer()),ledger:decoder.decode(await ledger.arrayBuffer())})});
  const {orders:o,ledger:l}=data.imported;$('message').textContent='訂單新增 '+o.inserted+'／略過 '+o.replayed+'；帳本新增 '+l.inserted+'／略過 '+l.replayed;
  await refresh();
 }catch(err){showError(err);}finally{button.disabled=false;}
});
refresh().catch(showError);
