import{c as n,b as o,e as c,d as l,C as i,g as e,X as s,i as r,j as y,D as p,n as m}from"./index-D2tGwdOd.js";import{E as u}from"./eye-off-DgHPsD7n.js";/**
 * @license lucide-vue-next v0.460.0 - ISC
 *
 * This source code is licensed under the ISC license.
 * See the LICENSE file in the root directory of this source tree.
 */const d=n("EyeIcon",[["path",{d:"M2.062 12.348a1 1 0 0 1 0-.696 10.75 10.75 0 0 1 19.876 0 1 1 0 0 1 0 .696 10.75 10.75 0 0 1-19.876 0",key:"1nclc0"}],["circle",{cx:"12",cy:"12",r:"3",key:"1v7zrd"}]]),h=["title"],C={key:0},_={__name:"CostEye",props:{label:{type:Boolean,default:!1}},setup(t){return(b,a)=>(o(),c("button",{type:"button",class:m(["cost-eye",t.label?"cost-eye-label":""]),title:e(s).showCost?"Hide buying prices":"Show buying prices",onClick:a[0]||(a[0]=p(f=>e(s).showCost=!e(s).showCost,["stop"]))},[(o(),l(i(e(s).showCost?e(u):e(d)),{class:"h-3.5 w-3.5"})),t.label?(o(),c("span",C,r(e(s).showCost?"Hide cost":"Show cost"),1)):y("",!0)],10,h))}};export{_};
