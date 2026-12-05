import{c as d,o as b,H as p,B as l,p as w,e as s,n as x,t as k,d as r,f as v,g as h,l as c,I as i,j as g,J as B}from"./index-BkcOqCju.js";/**
 * @license lucide-vue-next v0.460.0 - ISC
 *
 * This source code is licensed under the ISC license.
 * See the LICENSE file in the root directory of this source tree.
 */const I=d("SearchIcon",[["circle",{cx:"11",cy:"11",r:"8",key:"4ej97u"}],["path",{d:"m21 21-4.3-4.3",key:"1qie3q"}]]);/**
 * @license lucide-vue-next v0.460.0 - ISC
 *
 * This source code is licensed under the ISC license.
 * See the LICENSE file in the root directory of this source tree.
 */const S=d("XIcon",[["path",{d:"M18 6 6 18",key:"1bl5f8"}],["path",{d:"m6 6 12 12",key:"d8bk6v"}]]),j={class:"flex items-center justify-between border-b border-slate-100 px-5 py-3"},M={class:"text-base font-semibold text-slate-900"},$={class:"p-5"},z={key:0,class:"flex justify-end gap-2 border-t border-slate-100 px-5 py-3"},C={__name:"Modal",props:{title:String,size:{type:String,default:"md"},closable:{type:Boolean,default:!0}},emits:["close"],setup(e,{emit:m}){const f=e,a=m,u={sm:"max-w-sm",md:"max-w-lg",lg:"max-w-3xl",xl:"max-w-5xl"};function n(t){t.key==="Escape"&&f.closable&&a("close")}return b(()=>window.addEventListener("keydown",n)),p(()=>window.removeEventListener("keydown",n)),(t,o)=>(l(),w(B,{to:"body"},[s("div",{class:"fixed inset-0 z-40 flex items-start justify-center overflow-y-auto bg-slate-900/50 p-4 sm:items-center",onMousedown:o[1]||(o[1]=g(y=>e.closable&&a("close"),["self"]))},[s("div",{class:x(["card my-8 w-full",u[e.size]])},[s("div",j,[s("h3",M,k(e.title),1),e.closable?(l(),r("button",{key:0,class:"btn-ghost -mr-2 p-1.5",onClick:o[0]||(o[0]=y=>a("close"))},[v(h(S),{class:"h-5 w-5"})])):c("",!0)]),s("div",$,[i(t.$slots,"default")]),t.$slots.footer?(l(),r("div",z,[i(t.$slots,"footer")])):c("",!0)],2)],32)]))}};export{I as S,S as X,C as _};
