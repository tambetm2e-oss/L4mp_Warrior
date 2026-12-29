import {connectWindow} from './L4mpWindow.js';

const COLORS=[
    ['original','c_original','#5fe03a'],['hall','c_hall','#9a9a9a'],['sinine','c_blue','#2f7bff'],
    ['turkiis','c_turq','#19d6c8'],['kollane','c_yellow','#f2c91c'],['oranz','c_orange','#f2802a'],
    ['punane','c_red','#e23030'],['roosa','c_pink','#e83aa8'],['lilla','c_purple','#8a3ae8']
];
const LANGS=['en','pl','de','ru','et'];
let LANG='en';
const TR={
    head:{et:'L4mp seaded',en:'L4mp Settings',de:'L4mp-Einstellungen',pl:'Ustawienia L4mp',ru:'\u041d\u0430\u0441\u0442\u0440\u043e\u0439\u043a\u0438 L4mp'},
    tab1:{et:'\xdcldine',en:'General',de:'Allgemein',pl:'Og\xf3lne',ru:'\u041e\u0431\u0449\u0435\u0435'},
    tab4:{et:"MoE vaade",en:"MoE view",de:"MoE-Ansicht",pl:"Widok MoE",ru:"\u0412\u0438\u0434 MoE"},
    vTarget:{et:"Sihtmark (lahingus n\u00e4idatakse kahju vahet selle margiga)",en:"Target mark (battle shows the damage difference to it)",de:"Zielmarke (im Gefecht wird die Schadensdifferenz angezeigt)",pl:"Cel (w bitwie pokazuje r\u00f3\u017cnic\u0119 obra\u017ce\u0144)",ru:"\u0426\u0435\u043b\u044c (\u0432 \u0431\u043e\u044e \u043f\u043e\u043a\u0430\u0437\u044b\u0432\u0430\u0435\u0442\u0441\u044f \u0440\u0430\u0437\u043d\u0438\u0446\u0430 \u0443\u0440\u043e\u043d\u0430)"},
    vOff:{et:"V\u00e4lja",en:"Off",de:"Aus",pl:"Wy\u0142.",ru:"\u0412\u044b\u043a\u043b"},
    vMark:{et:". mark",en:". mark",de:". Marke",pl:". znak",ru:"-\u044f \u043e\u0442\u043c\u0435\u0442\u043a\u0430"},
    vSize:{et:"Paneeli suurus",en:"Panel size",de:"Panelgr\u00f6\u00dfe",pl:"Rozmiar panelu",ru:"\u0420\u0430\u0437\u043c\u0435\u0440 \u043f\u0430\u043d\u0435\u043b\u0438"},
    vRows:{et:"Read lahingus (SHIFT / CTRL)",en:"Battle rows (SHIFT / CTRL)",de:"Zeilen im Gefecht (SHIFT / STRG)",pl:"Wiersze w bitwie (SHIFT / CTRL)",ru:"\u0421\u0442\u0440\u043e\u043a\u0438 \u0432 \u0431\u043e\u044e (SHIFT / CTRL)"},
    vTgt:{et:'Siht',en:'Target',de:'Ziel',pl:'Cel',ru:'\u0426\u0435\u043b\u044c'},
    vCh:{et:"Damage / Spotting / Tracking",en:"Damage / Spotting / Tracking",de:"Damage / Spotting / Tracking",pl:"Damage / Spotting / Tracking",ru:"Damage / Spotting / Tracking"},
    vComb:{et:"Combined",en:"Combined",de:"Combined",pl:"Combined",ru:"Combined"},
    vHold:{et:"Hold / To go",en:"Hold / To go",de:"Hold / To go",pl:"Hold / To go",ru:"Hold / To go"},
    vNote:{et:'Over / Under target: alati roheline / punane. Sihi valid garaa\u017ei tabelis (klikk 1 / 2 / 3).',en:'Over / Under target: always green / red. Pick the target in the Garage table (click 1 / 2 / 3).',de:'Over / Under target: immer gr\u00fcn / rot. Ziel in der Garage w\u00e4hlen (Klick 1 / 2 / 3).',pl:'Over / Under target: zawsze zielony / czerwony. Cel wybierz w garażu (klik 1 / 2 / 3).',ru:'Over / Under target: \u0432\u0441\u0435\u0433\u0434\u0430 \u0437\u0435\u043b\u0451\u043d\u044b\u0439 / \u043a\u0440\u0430\u0441\u043d\u044b\u0439. \u0426\u0435\u043b\u044c \u2014 \u0432 \u0442\u0430\u0431\u043b\u0438\u0446\u0435 \u0430\u043d\u0433\u0430\u0440\u0430.'},
    tab2:{et:'MoE tahvel',en:'MoE panel',de:'MoE-Panel',pl:'Panel MoE',ru:'\u041f\u0430\u043d\u0435\u043b\u044c MoE'},
    tab3:{et:'Sihik',en:'Reticle',de:'Zielkreis',pl:'Celownik',ru:'\u041f\u0440\u0438\u0446\u0435\u043b'},
    logoTitle:{et:'Logo v\xe4rv',en:'Logo colour',de:'Logofarbe',pl:'Kolor logo',ru:'\u0426\u0432\u0435\u0442 \u043b\u043e\u0433\u043e\u0442\u0438\u043f\u0430'},
    sel:{et:'Valitud: ',en:'Selected: ',de:'Gew\xe4hlt: ',pl:'Wybrano: ',ru:'\u0412\u044b\u0431\u0440\u0430\u043d\u043e: '},
    markerTitle:{et:'Markeri distants: v\xe4rv ja suurus',en:'Distance marker: colour and size',de:'Entfernungsmarker: Farbe und Gr\xf6\xdfe',pl:'Znacznik odleg\u0142o\u015bci: kolor i rozmiar',ru:'\u041c\u0430\u0440\u043a\u0435\u0440 \u0434\u0438\u0441\u0442\u0430\u043d\u0446\u0438\u0438: \u0446\u0432\u0435\u0442 \u0438 \u0440\u0430\u0437\u043c\u0435\u0440'},
    curColor:{et:'Praegune v\xe4rv',en:'Current colour',de:'Aktuelle Farbe',pl:'Obecny kolor',ru:'\u0422\u0435\u043a\u0443\u0449\u0438\u0439 \u0446\u0432\u0435\u0442'},
    markerCapt:{et:'Eelvaade: nii n\xe4eb tankide kohal distants v\xe4lja (123 m = 123 meetrit)',en:'Preview: this is how the distance looks above vehicles (123 m = 123 metres)',de:'Vorschau: So sieht die Entfernung \xfcber den Fahrzeugen aus (123 m = 123 Meter)',pl:'Podgl\u0105d: tak wygl\u0105da odleg\u0142o\u015b\u0107 nad pojazdami (123 m = 123 metry)',ru:'\u041f\u0440\u0435\u0434\u043f\u0440\u043e\u0441\u043c\u043e\u0442\u0440: \u0442\u0430\u043a \u0432\u044b\u0433\u043b\u044f\u0434\u0438\u0442 \u0434\u0438\u0441\u0442\u0430\u043d\u0446\u0438\u044f \u043d\u0430\u0434 \u043c\u0430\u0448\u0438\u043d\u0430\u043c\u0438 (123 m = 123 \u043c\u0435\u0442\u0440\u0430)'},
    size:{et:'Suurus',en:'Size',de:'Gr\xf6\xdfe',pl:'Rozmiar',ru:'\u0420\u0430\u0437\u043c\u0435\u0440'},
    save:{et:'Salvesta',en:'Save',de:'Speichern',pl:'Zapisz',ru:'\u0421\u043e\u0445\u0440\u0430\u043d\u0438\u0442\u044c'},
    saved:{et:'Salvestatud',en:'Saved',de:'Gespeichert',pl:'Zapisano',ru:'\u0421\u043e\u0445\u0440\u0430\u043d\u0435\u043d\u043e'},
    saveFail:{et:'Salvestamine eba\xf5nnestus',en:'Saving failed',de:'Speichern fehlgeschlagen',pl:'Zapis nie powi\xf3d\u0142 si\u0119',ru:'\u041d\u0435 \u0443\u0434\u0430\u043b\u043e\u0441\u044c \u0441\u043e\u0445\u0440\u0430\u043d\u0438\u0442\u044c'},
    unsaved:{et:'Salvestamata muudatused',en:'Unsaved changes',de:'Nicht gespeicherte \xc4nderungen',pl:'Niezapisane zmiany',ru:'\u041d\u0435\u0441\u043e\u0445\u0440\u0430\u043d\u0451\u043d\u043d\u044b\u0435 \u0438\u0437\u043c\u0435\u043d\u0435\u043d\u0438\u044f'},
    saving:{et:'Salvestan...',en:'Saving...',de:'Speichere...',pl:'Zapisywanie...',ru:'\u0421\u043e\u0445\u0440\u0430\u043d\u0435\u043d\u0438\u0435...'},
    moeG:{et:'MoE tahvel garaa\u017eis: tausta l\xe4bipaistvus (0% = l\xe4bipaistev)',en:'MoE panel in the Garage: background opacity (0% = transparent)',de:'MoE-Panel in der Garage: Deckkraft des Hintergrunds (0 % = durchsichtig)',pl:'Panel MoE w gara\u017cu: krycie t\u0142a (0% = przezroczysty)',ru:'\u041f\u0430\u043d\u0435\u043b\u044c MoE \u0432 \u0410\u043d\u0433\u0430\u0440\u0435: \u043d\u0435\u043f\u0440\u043e\u0437\u0440\u0430\u0447\u043d\u043e\u0441\u0442\u044c \u0444\u043e\u043d\u0430 (0% = \u043f\u0440\u043e\u0437\u0440\u0430\u0447\u043d\u044b\u0439)'},
    moeB:{et:'MoE tahvel lahingus: tausta l\xe4bipaistvus (0% = l\xe4bipaistev)',en:'MoE panel in battle: background opacity (0% = transparent)',de:'MoE-Panel im Gefecht: Deckkraft des Hintergrunds (0 % = durchsichtig)',pl:'Panel MoE w bitwie: krycie t\u0142a (0% = przezroczysty)',ru:'\u041f\u0430\u043d\u0435\u043b\u044c MoE \u0432 \u0431\u043e\u044e: \u043d\u0435\u043f\u0440\u043e\u0437\u0440\u0430\u0447\u043d\u043e\u0441\u0442\u044c \u0444\u043e\u043d\u0430 (0% = \u043f\u0440\u043e\u0437\u0440\u0430\u0447\u043d\u044b\u0439)'},
    bg:{et:'Taust',en:'Background',de:'Hintergrund',pl:'T\u0142o',ru:'\u0424\u043e\u043d'},
    tcolor:{et:'Teksti v\xe4rv',en:'Text colour',de:'Textfarbe',pl:'Kolor tekstu',ru:'\u0426\u0432\u0435\u0442 \u0442\u0435\u043a\u0441\u0442\u0430'},
    retTitle:{et:'Sihiku ringi v\xe4rv ja paksus',en:'Reticle ring colour and thickness',de:'Farbe und St\xe4rke des Zielrings',pl:'Kolor i grubo\u015b\u0107 pier\u015bcienia celownika',ru:'\u0426\u0432\u0435\u0442 \u0438 \u0442\u043e\u043b\u0449\u0438\u043d\u0430 \u043a\u043e\u043b\u044c\u0446\u0430 \u043f\u0440\u0438\u0446\u0435\u043b\u0430'},
    retCapt:{et:'Muutub j\xe4rgmises lahingus. Ring j\xe4\xe4b alati sinu v\xe4rvi. Keskel on L4mp + (l\xe4bistuse v\xe4rv), triibulist t\xe4idet pole.',en:'Applies in your next battle. The ring always keeps your colour. The centre shows the L4mp + (penetration colour); there is no striped fill.',de:'Gilt ab dem n\xe4chsten Gefecht. Der Ring beh\xe4lt immer deine Farbe. In der Mitte ist das L4mp-+ (Durchschlagsfarbe), eine Streifenf\xfcllung gibt es nicht.',pl:'Zmiana dzia\u0142a od nast\u0119pnej bitwy. Pier\u015bcie\u0144 zawsze ma tw\xf3j kolor. Po\u015brodku jest L4mp + (kolor przebicia), bez paskowanego wype\u0142nienia.',ru:'\u041f\u0440\u0438\u043c\u0435\u043d\u044f\u0435\u0442\u0441\u044f \u0432 \u0441\u043b\u0435\u0434\u0443\u044e\u0449\u0435\u043c \u0431\u043e\u044e. \u041a\u043e\u043b\u044c\u0446\u043e \u0432\u0441\u0435\u0433\u0434\u0430 \u0441\u043e\u0445\u0440\u0430\u043d\u044f\u0435\u0442 \u0432\u0430\u0448 \u0446\u0432\u0435\u0442. \u0412 \u0446\u0435\u043d\u0442\u0440\u0435 \u2014 L4mp + (\u0446\u0432\u0435\u0442 \u043f\u0440\u043e\u0431\u0438\u0442\u0438\u044f), \u043f\u043e\u043b\u043e\u0441\u0430\u0442\u043e\u0439 \u0437\u0430\u043b\u0438\u0432\u043a\u0438 \u043d\u0435\u0442.'},
    retStyleTitle:{et:'Sihiku ringi kuju (vali \xfcks)',en:'Reticle ring style (choose one)',de:'Ringstil (einen w\xe4hlen)',pl:'Styl pier\u015bcienia (wybierz jeden)',ru:'\u0421\u0442\u0438\u043b\u044c \u043a\u043e\u043b\u044c\u0446\u0430 (\u0432\u044b\u0431\u0435\u0440\u0438\u0442\u0435)'},
    st1:{et:'Ring I',en:'Ring I',de:'Ring I',pl:'Pier\u015bcie\u0144 I',ru:'\u041a\u043e\u043b\u044c\u0446\u043e I'},
    st2:{et:'Ring II',en:'Ring II',de:'Ring II',pl:'Pier\u015bcie\u0144 II',ru:'\u041a\u043e\u043b\u044c\u0446\u043e II'},
    st3:{et:'Ring III',en:'Ring III',de:'Ring III',pl:'Pier\u015bcie\u0144 III',ru:'\u041a\u043e\u043b\u044c\u0446\u043e III'},
    st4:{et:'Ring IV',en:'Ring IV',de:'Ring IV',pl:'Pier\u015bcie\u0144 IV',ru:'\u041a\u043e\u043b\u044c\u0446\u043e IV'},
    sd1:{et:'Laadimisel must',en:'Black while reloading',de:'Beim Nachladen schwarz',pl:'Czarny podczas prze\u0142adowania',ru:'\u0427\u0451\u0440\u043d\u043e\u0435 \u043f\u0440\u0438 \u043f\u0435\u0440\u0435\u0437\u0430\u0440\u044f\u0434\u043a\u0435'},
    sd2:{et:'Laadimisel punane',en:'Red while reloading',de:'Beim Nachladen rot',pl:'Czerwony podczas prze\u0142adowania',ru:'\u041a\u0440\u0430\u0441\u043d\u043e\u0435 \u043f\u0440\u0438 \u043f\u0435\u0440\u0435\u0437\u0430\u0440\u044f\u0434\u043a\u0435'},
    sd3:{et:'Alati \xfcks v\xe4rv',en:'Always one colour',de:'Immer eine Farbe',pl:'Zawsze jeden kolor',ru:'\u0412\u0441\u0435\u0433\u0434\u0430 \u043e\u0434\u0438\u043d \u0446\u0432\u0435\u0442'},
    sd4:{et:'Ring n\xe4itab laadimist',en:'Ring shows reload',de:'Ring zeigt Nachladen',pl:'Pier\u015bcie\u0144 pokazuje prze\u0142adowanie',ru:'\u041a\u043e\u043b\u044c\u0446\u043e \u043f\u043e\u043a\u0430\u0437\u044b\u0432\u0430\u0435\u0442 \u043f\u0435\u0440\u0435\u0437\u0430\u0440\u044f\u0434\u043a\u0443'},
    thickPre:{et:'Paksus: ',en:'Thickness: ',de:'St\xe4rke: ',pl:'Grubo\u015b\u0107: ',ru:'\u0422\u043e\u043b\u0449\u0438\u043d\u0430: '},
    thickPost:{et:'% suurem (0\u201359)',en:'% larger (0\u201359)',de:'% dicker (0\u201359)',pl:'% wi\u0119ksza (0\u201359)',ru:'% \u0431\u043e\u043b\u044c\u0448\u0435 (0\u201359)'},
    preview:{et:'Eelvaade',en:'Preview',de:'Vorschau',pl:'Podgl\u0105d',ru:'\u041f\u0440\u0435\u0434\u043f\u0440\u043e\u0441\u043c\u043e\u0442\u0440'},
    c_original:{et:'Originaal',en:'Original',de:'Original',pl:'Orygina\u0142',ru:'\u041e\u0440\u0438\u0433\u0438\u043d\u0430\u043b'},
    c_hall:{et:'Hall',en:'Grey',de:'Grau',pl:'Szary',ru:'\u0421\u0435\u0440\u044b\u0439'},
    c_white:{et:'Valge',en:'White',de:'Wei\xdf',pl:'Bia\u0142y',ru:'\u0411\u0435\u043b\u044b\u0439'},
    c_green:{et:'Roheline',en:'Green',de:'Gr\xfcn',pl:'Zielony',ru:'\u0417\u0435\u043b\u0451\u043d\u044b\u0439'},
    c_yellow:{et:'Kollane',en:'Yellow',de:'Gelb',pl:'\u017b\xf3\u0142ty',ru:'\u0416\u0451\u043b\u0442\u044b\u0439'},
    c_orange:{et:'Oranz',en:'Orange',de:'Orange',pl:'Pomara\u0144czowy',ru:'\u041e\u0440\u0430\u043d\u0436\u0435\u0432\u044b\u0439'},
    c_red:{et:'Punane',en:'Red',de:'Rot',pl:'Czerwony',ru:'\u041a\u0440\u0430\u0441\u043d\u044b\u0439'},
    c_turq:{et:'T\xfcrkiis',en:'Turquoise',de:'T\xfcrkis',pl:'Turkusowy',ru:'\u0411\u0438\u0440\u044e\u0437\u043e\u0432\u044b\u0439'},
    c_blue:{et:'Sinine',en:'Blue',de:'Blau',pl:'Niebieski',ru:'\u0421\u0438\u043d\u0438\u0439'},
    c_pink:{et:'Roosa',en:'Pink',de:'Rosa',pl:'R\xf3\u017cowy',ru:'\u0420\u043e\u0437\u043e\u0432\u044b\u0439'},
    c_purple:{et:'Lilla',en:'Purple',de:'Lila',pl:'Fioletowy',ru:'\u0424\u0438\u043e\u043b\u0435\u0442\u043e\u0432\u044b\u0439'},
};
const t=key=>{const e=TR[key];return e?(e[LANG]||e.en):key;};

const SIDE_W=200;
const DESIGN_W=640+SIDE_W,DESIGN_H=760;
let panelEl=null;
function clientRem(){
    try{
        if(typeof viewEnv.getClientSizeRem==='function'){
            const v=viewEnv.getClientSizeRem();
            const w=v&&(v.width!==undefined?v.width:(v.x!==undefined?v.x:v[0]));
            const h=v&&(v.height!==undefined?v.height:(v.y!==undefined?v.y:v[1]));
            if(Number.isFinite(w)&&Number.isFinite(h)&&w>0&&h>0)return [w,h];
        }
    }catch(error){}
    return null;
}
// Whole panel is scaled down uniformly when the screen is too small for it.
function fitSize(){
    const client=clientRem();
    let k=1;
    if(client)k=Math.min(1,client[0]*0.92/DESIGN_W,client[1]*0.92/DESIGN_H);
    k=Math.max(0.4,Math.floor(k*100)/100);
    if(panelEl){panelEl.style.transformOrigin='0 0';panelEl.style.transform=k<1?'scale('+k+')':'none';}
    return [Math.ceil(DESIGN_W*k),Math.ceil(DESIGN_H*k)];
}

connectWindow({size:fitSize,mount:({send,consume})=>{
    const style=document.createElement('style');
    style.textContent=`#l4mp-settings-panel{position:relative;box-sizing:border-box;width:840rem;height:760rem;border:1rem solid #77715e;border-radius:2rem;background:#27251e;color:#e5dfcc;font-size:14rem;pointer-events:auto}
#l4mp-settings-panel .head{display:flex;flex-direction:row;align-items:center;justify-content:space-between;box-sizing:border-box;height:36rem;line-height:36rem;padding:0 48rem 0 14rem;border-bottom:1rem solid #77715e;font-size:16rem}
#l4mp-settings-panel .close{position:absolute;top:5rem;right:8rem;width:26rem;height:26rem;padding:0;border:1rem solid #77715e;border-radius:2rem;background:#27251e;color:#e5dfcc;font-size:14rem;cursor:pointer}
#l4mp-settings-panel .close:hover{border-color:#c6ad77;background:#403728}
#l4mp-settings-panel .body{padding:14rem 14rem;margin-left:200rem}
#l4mp-settings-panel .title{color:#b8b29e;margin-bottom:10rem}
#l4mp-settings-panel .grid{display:flex;flex-wrap:wrap}
#l4mp-settings-panel .sw{box-sizing:border-box;width:44rem;height:44rem;margin:0 10rem 10rem 0;border:2rem solid #5b5646;border-radius:3rem;cursor:pointer}
#l4mp-settings-panel .sw:hover{border-color:#c6ad77}
#l4mp-settings-panel .sw.on{border-color:#ffffff}
#l4mp-settings-panel .cur{color:#b8b29e;margin-top:4rem}
#l4mp-settings-panel .sect{margin-top:16rem;border-top:1rem solid #5b5646;padding-top:12rem}
#l4mp-settings-panel .row{display:flex;align-items:center;height:26rem}
#l4mp-settings-panel .row .lab{width:52rem;color:#b8b29e}
#l4mp-settings-panel .track{position:relative;width:380rem;height:8rem;margin:0 12rem;border-radius:4rem;background:#3a362b;cursor:pointer}
#l4mp-settings-panel .knob{position:absolute;top:-4rem;width:8rem;height:16rem;margin-left:-4rem;border-radius:2rem;background:#e5dfcc;border:1rem solid #77715e}
#l4mp-settings-panel .val{width:34rem;text-align:right;color:#b8b29e}
#l4mp-settings-panel .hexrow{display:flex;align-items:center;margin-top:8rem}
#l4mp-settings-panel .now{width:44rem;height:26rem;margin-right:10rem;border:2rem solid #e5dfcc;border-radius:2rem}
#l4mp-settings-panel .hex{box-sizing:border-box;width:92rem;height:26rem;padding:0 6rem;border:1rem solid #77715e;border-radius:2rem;background:#1c1a15;color:#e5dfcc;font-size:14rem}
#l4mp-settings-panel .capt{margin-left:14rem;max-width:300rem;color:#b8b29e;font-size:13rem}
#l4mp-settings-panel .prevrow{margin-top:10rem}
#l4mp-settings-panel .rprev{margin-top:10rem;width:120rem;height:120rem;border:1rem solid #5b5646;border-radius:2rem;background:#12110d;position:relative}
#l4mp-settings-panel .rring{position:absolute;left:30rem;top:30rem;width:60rem;height:60rem;border-style:solid;border-radius:60rem}
#l4mp-settings-panel .rstyles{display:flex;margin-top:4rem}
#l4mp-settings-panel .rbox{box-sizing:border-box;width:140rem;height:118rem;margin-right:8rem;border:2rem solid #5b5646;border-radius:3rem;background:#12110d;text-align:center;cursor:pointer;position:relative}
#l4mp-settings-panel .rbox:hover{border-color:#c6ad77}
#l4mp-settings-panel .rbox.on{border-color:#ffffff}
#l4mp-settings-panel .rbmini{position:absolute;left:46rem;top:10rem;width:48rem;height:48rem}
#l4mp-settings-panel .rbring{position:absolute;left:0;top:0;width:48rem;height:48rem;border-style:solid;border-radius:48rem;box-sizing:border-box}
#l4mp-settings-panel .rbdot{position:absolute;left:22rem;top:22rem;width:4rem;height:4rem;border-radius:4rem}
#l4mp-settings-panel .rbname{position:absolute;left:0;right:0;top:66rem;color:#e5dfcc;font-size:14rem}
#l4mp-settings-panel .rbdesc{position:absolute;left:0;right:0;top:86rem;color:#b8b29e;font-size:12rem}
#l4mp-settings-panel .rdot{position:absolute;left:58rem;top:58rem;width:4rem;height:4rem;border-radius:4rem}
#l4mp-settings-panel .foot{position:absolute;left:0;right:0;bottom:0;height:56rem;display:flex;align-items:center;padding:0 14rem;border-top:1rem solid #77715e;background:#27251e}
#l4mp-settings-panel .save{height:30rem;padding:0 18rem;border:1rem solid #f5a742;border-radius:2rem;background:#d9731a;color:#ffffff;font-size:14rem;cursor:pointer}
#l4mp-settings-panel .save:hover{border-color:#ffd08a;background:#ef8626}
#l4mp-settings-panel .save.off{opacity:0.4;cursor:default;border-color:#77715e;background:#403728;color:#e5dfcc}
#l4mp-settings-panel .state{margin-left:14rem;color:#b8b29e}
#l4mp-settings-panel .prev{margin-left:0;width:120rem;height:40rem;line-height:40rem;text-align:center;border:1rem solid #5b5646;border-radius:2rem;background:#12110d;font-family:Arial,sans-serif;font-weight:bold;font-size:14rem}
#l4mp-settings-panel .pre{display:flex;margin-top:10rem}
#l4mp-settings-panel .pre .sw{width:30rem;height:22rem;margin:0 8rem 0 0}
#l4mp-settings-panel .tsteps{display:flex;margin-top:8rem}
#l4mp-settings-panel .tst{width:44rem;height:26rem;line-height:22rem;text-align:center;color:#e6dcc0;font-size:13rem;background:#2d2a21}
#l4mp-settings-panel .tabs{position:absolute;left:0;top:37rem;bottom:56rem;width:200rem;box-sizing:border-box;display:flex;flex-direction:column;padding:12rem 12rem 0 12rem;border-right:1rem solid #77715e}
#l4mp-settings-panel .tab{box-sizing:border-box;width:176rem;height:36rem;line-height:34rem;padding:0 12rem;margin:0 0 8rem 0;text-align:left;border:1rem solid #5b5646;border-radius:2rem;background:#27251e;color:#b8b29e;font-size:14rem;cursor:pointer}
#l4mp-settings-panel .tab:hover{border-color:#c6ad77}
#l4mp-settings-panel .tab.on{border-color:#e5dfcc;color:#e5dfcc;background:#403728}
#l4mp-settings-panel .page3 .row .lab{width:70rem}
#l4mp-settings-panel .page3 .track{width:340rem}
#l4mp-settings-panel .moesw{margin-bottom:6rem}
#l4mp-settings-panel .moev{margin-bottom:10rem;padding-bottom:8rem;border-bottom:1rem solid #5b5646}
#l4mp-settings-panel .vrow{display:flex;align-items:center;margin:5rem 0}
#l4mp-settings-panel .vlab{width:100rem}
#l4mp-settings-panel .vcl{margin-right:18rem}
#l4mp-settings-panel .vbtn{min-width:40rem;height:26rem;line-height:24rem;padding:0 10rem;margin-right:6rem;text-align:center;border:1rem solid #5b5646;border-radius:2rem;background:#27251e;color:#b8b29e;font-size:14rem;cursor:pointer}
#l4mp-settings-panel .vbtn.on{border-color:#f2802a;color:#1d1b15;background:#f2802a;font-weight:bold}
#l4mp-settings-panel .vbox{width:16rem;height:16rem;line-height:16rem;margin-right:8rem;border:1rem solid #e5dfcc;text-align:center;font-size:13rem;color:#e5dfcc;cursor:pointer}
#l4mp-settings-panel .vbox{background:#f2802a;border-color:#f2802a;color:#1d1b15}
#l4mp-settings-panel .vbox.off{border-color:#5b5646;color:transparent;background:#27251e}
#l4mp-settings-panel .vnote{color:#b8b29e;font-size:12rem;margin-top:10rem}
#l4mp-settings-panel .vval{width:56rem;text-align:center;color:#e5dfcc;font-size:15rem}
#l4mp-settings-panel .lab2{color:#b8b29e;margin-top:6rem}
#l4mp-settings-panel .moesw .row{height:22rem}
#l4mp-settings-panel .moesw .row .lab{width:70rem}
#l4mp-settings-panel .moesw .track{width:340rem}
#l4mp-settings-panel .chk{width:170rem;height:30rem;margin-left:14rem;border:1rem solid #5b5646;background-image:linear-gradient(135deg,#d9d9d9 0%,#d9d9d9 25%,#3a5a7a 25%,#3a5a7a 50%,#d9d9d9 50%,#d9d9d9 75%,#3a5a7a 75%,#3a5a7a 100%);background-size:30rem 30rem}
#l4mp-settings-panel .chk .in{height:30rem;line-height:30rem;text-align:center;color:#edf2f7;font-family:Arial,sans-serif;font-weight:bold;font-size:14rem}
#l4mp-settings-panel .langs{display:flex;flex-direction:row;flex-wrap:nowrap;align-items:center}
#l4mp-settings-panel .lg{flex:none;white-space:nowrap;line-height:22rem;height:24rem;padding:0 8rem;margin-left:4rem;border:1rem solid #5b5646;border-radius:2rem;background:#27251e;color:#b8b29e;font-size:12rem;cursor:pointer}
#l4mp-settings-panel .lg:hover{border-color:#c6ad77}
#l4mp-settings-panel .lg.on{border-color:#e5dfcc;color:#e5dfcc;background:#403728}`;
    const panel=document.createElement('div');panel.id='l4mp-settings-panel';panelEl=panel;fitSize();
    panel.innerHTML='<div class="head"><span class="i18n" data-i="head"></span><div class="langs"></div></div><button type="button" class="close">X</button><div class="tabs"><button type="button" class="tab on" data-p="1"><span class="i18n" data-i="tab1"></span></button><button type="button" class="tab" data-p="2"><span class="i18n" data-i="tab2"></span></button><button type="button" class="tab" data-p="3"><span class="i18n" data-i="tab3"></span></button></div><div class="body page1"><div class="logoblock"><div class="title i18n" data-i="logoTitle"></div><div class="grid"></div><div class="cur"></div></div><div class="sect markersect"><div class="title i18n" data-i="markerTitle"></div><div class="sliders"></div><div class="hexrow"><div class="now i18nt" data-it="curColor"></div><input class="hex" type="text" maxlength="7"><div class="capt i18n" data-i="markerCapt"></div></div><div class="prevrow"><div class="prev">123 m</div></div><div class="pre"></div></div></div><div class="body page2" style="display:none"></div><div class="body page3" style="display:none"></div><div class="foot"><button type="button" class="save"><span class="i18n" data-i="save"></span></button><div class="state"></div></div>';
    const grid=panel.querySelector('.grid');
    const cur=panel.querySelector('.cur');
    const cells={};
    let curLogo='original';
    const titleCells=[];
    function mark(id){
        curLogo=id;
        for(const key of Object.keys(cells))cells[key].className=key===id?'sw on':'sw';
        const found=COLORS.find(item=>item[0]===id);
        cur.textContent=t('sel')+(found?t(found[1]):'');
    }
    const listeners=[];
    for(const [id,label,hex] of COLORS){
        const cell=document.createElement('div');
        cell.className='sw';cell.style.background=hex;cell.title=t(label);titleCells.push([cell,label]);
        const pick=event=>{mark(id);change('logo',{id});consume(event);};
        cell.addEventListener('click',pick);
        listeners.push([cell,pick]);
        cells[id]=cell;grid.appendChild(cell);
    }
    mark('original');
    function read(){
        try{
            const model=window.model;
            if(model&&typeof model.payload==='string'&&model.payload){
                const packet=JSON.parse(model.payload);
                if(packet&&packet.lang&&!dirty&&LANGS.includes(packet.lang)&&packet.lang!==LANG){LANG=packet.lang;applyTexts();}
                if(packet&&packet.have){HAVE=packet.have;applyHave();}
                if(packet&&packet.logo&&!dirty)mark(packet.logo);
                if(packet&&packet.saved!==undefined){if(packet.saved){saving=false;dirty=false;for(const key of Object.keys(pending))delete pending[key];}else{saving=false;}refreshSave();setState(packet.saved?'saved':'saveFail');}
                if(packet&&!dirty&&packet.reticle!==undefined&&reticle.set){reticle.set(packet.reticle==='original'?null:packet.reticle);if(reticle.setThick)reticle.setThick(packet.reticleThick||0);if(reticle.setStyle&&packet.reticleStyle)reticle.setStyle(packet.reticleStyle);}
                if(packet&&!dirty&&dragging<0){for(const [sec,key] of [[moeSec.garage,'moeGarage'],[moeSec.battle,'moeBattle']]){if(sec&&packet[key])sec.set(packet[key].bg,packet[key].alpha,packet[key].text);}}
                if(packet&&packet.moeView&&!dirty)setV(packet.moeView);
                if(packet&&packet.marker&&!dirty&&dragging<0&&document.activeElement!==hexInput)setHex(packet.marker,false);
                if(packet&&Number.isFinite(packet.markerSize)&&!dirty&&dragging<0){rgb[3]=packet.markerSize;paint();}
            }
        }catch(error){}
    }
    const subscription=viewEnv.addDataChangedCallback('model',0,true);
    engine.on('viewEnv.onDataChanged',read);
    const timers=[0,50,200,700].map(delay=>window.setTimeout(read,delay));

    // ---- marker distance colour: RGB sliders + hex + presets ----
    const rgb=[192,192,192,14];
    const RANGE=[[0,255],[0,255],[0,255],[10,30]];
    const sliders=panel.querySelector('.sliders');
    const hexInput=panel.querySelector('.hex');
    const prev=panel.querySelector('.prev');
    const stateEl=panel.querySelector('.state');
    let stateKey='';
    function setState(key){stateKey=key;stateEl.textContent=key?t(key):'';}
    const saveBtn=panel.querySelector('.save');
    // One Save button for ALL settings: every section registers its pending change here.
    const pending={};
    let dirty=false;
    let saving=false;
    function refreshSave(){saveBtn.className=(saving||Object.keys(pending).length===0)?'save off':'save';}
    function change(section,data){if(saving)return;pending[section]=data;dirty=true;setState('unsaved');refreshSave();}
    const markDirty=()=>change('marker',{hex:toHex(),size:rgb[3]});
    const now=panel.querySelector('.now');
    const barParts=[];
    const toHex=()=>'#'+rgb.slice(0,3).map(v=>v.toString(16).padStart(2,'0')).join('').toUpperCase();
    function paint(){
        const hex=toHex();
        prev.style.color=hex;
        prev.style.fontSize=rgb[3]+'rem';
        now.style.backgroundColor=hex;
        if(document.activeElement!==hexInput)hexInput.value=hex;
        barParts.forEach((part,i)=>{part.knob.style.left=((rgb[i]-RANGE[i][0])/(RANGE[i][1]-RANGE[i][0])*100)+'%';part.val.textContent=String(rgb[i]);});
    }
    function setHex(hex,commit){
        if(!/^#[0-9a-fA-F]{6}$/.test(hex))return false;
        for(let i=0;i<3;i++)rgb[i]=parseInt(hex.substr(1+2*i,2),16);
        paint();if(commit)markDirty();return true;
    }
    let dragging=-1;
    function fromEvent(i,event){
        const rect=barParts[i].track.getBoundingClientRect();
        let t=(event.clientX-rect.left)/Math.max(1,rect.width);
        rgb[i]=Math.max(RANGE[i][0],Math.min(RANGE[i][1],Math.round(RANGE[i][0]+t*(RANGE[i][1]-RANGE[i][0]))));paint();
    }
    const trackListeners=[];
    ['R','G','B','Suurus'].forEach((name,i)=>{
        const row=document.createElement('div');row.className='row';
        row.innerHTML='<div class="lab'+(i===3?' i18n" data-i="size':'')+'">'+(i===3?t('size'):name)+'</div><div class="track"><div class="knob"></div></div><div class="val"></div>';
        sliders.appendChild(row);
        const track=row.querySelector('.track');
        barParts.push({track,knob:row.querySelector('.knob'),val:row.querySelector('.val')});
        const begin=event=>{dragging=i;fromEvent(i,event);consume(event);};
        track.addEventListener('mousedown',begin);trackListeners.push([track,begin]);
    });
    const onMove=event=>{if(dragging>=0)fromEvent(dragging,event);};
    const onUp=()=>{if(dragging>=0){dragging=-1;markDirty();}};
    window.addEventListener('mousemove',onMove);
    window.addEventListener('mouseup',onUp,true);
    const commitHex=()=>{if(!setHex(hexInput.value.trim().startsWith('#')?hexInput.value.trim():'#'+hexInput.value.trim(),true))paint();};
    hexInput.addEventListener('change',commitHex);
    hexInput.addEventListener('keydown',event=>{event.stopPropagation();if(event.key==='Enter'){commitHex();hexInput.blur();}});
    const presetBox=panel.querySelector('.pre');
    const presetListeners=[];
    [['#C0C0C0','c_hall'],['#FFFFFF','c_white'],['#6EF53C','c_green'],['#F2C91C','c_yellow'],['#F2802A','c_orange'],['#E23030','c_red'],['#19D6C8','c_turq'],['#3DA8FF','c_blue']].forEach(([hex,label])=>{
        const cell=document.createElement('div');cell.className='sw';cell.style.background=hex;cell.title=t(label);titleCells.push([cell,label]);
        const pick=event=>{setHex(hex,true);consume(event);};
        cell.addEventListener('click',pick);presetListeners.push([cell,pick]);presetBox.appendChild(cell);
    });

    // ---- MoE board background (garage + battle): colour + opacity. Stars and +/- keep their colours. ----
    const moeSec={};
    const moeCleanups=[];
    const page2=panel.querySelector('.page2');
    const MOE_PRESETS=[];const _unused=['#0C131B','#000000','#1B1B1B','#202A38','#2B1B1B','#1B2B1B','#3A3A3A','#FFFFFF'];
    function moeSection(mode,title,defBg,defAlpha){
        const box=document.createElement('div');box.className='moesw';
        box.innerHTML='<div class="title"></div><div class="sl"></div><div class="hexrow"><div class="now"></div><input class="hex bhex" type="text" maxlength="7"><div class="chk"><div class="in">MoE 62.04%</div></div></div><div class="pre bpre"></div><div class="lab2 i18n" data-i="tcolor"></div><div class="hexrow"><div class="now tnow"></div><input class="hex thex" type="text" maxlength="7"></div><div class="pre tpre"></div>';
        const titleEl=box.querySelector('.title');titleEl.className='title i18n';titleEl.setAttribute('data-i',title);titleEl.textContent=t(title);
        page2.appendChild(box);
        box.querySelector('.bhex').style.display='none';box.querySelector('.now').style.display='none';box.querySelector('.bpre').style.display='none';
        const v=[parseInt(defBg.substr(1,2),16),parseInt(defBg.substr(3,2),16),parseInt(defBg.substr(5,2),16),defAlpha];
        const R=[[0,255],[0,255],[0,255],[0,100]];
        const parts=[];const hexEl=box.querySelector('.bhex'),nowEl=box.querySelector('.now'),inEl=box.querySelector('.in');
        const hex=()=>'#'+v.slice(0,3).map(x=>x.toString(16).padStart(2,'0')).join('').toUpperCase();
        const paintM=()=>{
            const h=hex();nowEl.style.backgroundColor=h;
            inEl.style.backgroundColor='rgba('+v[0]+','+v[1]+','+v[2]+','+(v[3]/100)+')';
            if(document.activeElement!==hexEl)hexEl.value=h;
            parts.forEach((p,i)=>{p.knob.style.left=((v[i]-R[i][0])/(R[i][1]-R[i][0])*100)+'%';p.val.textContent=String(v[i])+(i===3?'%':'');});
        };
        let tx='#EDF2F7';
        const thexEl=box.querySelector('.thex'),tnow=box.querySelector('.tnow');
        const paintT=()=>{tnow.style.backgroundColor=tx;inEl.style.color=tx;if(document.activeElement!==thexEl)thexEl.value=tx;};
        const commit=()=>change('moe_'+mode,{bg:hex(),alpha:v[3],text:tx});
        const setT=h=>{if(/^#[0-9a-fA-F]{6}$/.test(h)){tx=h.toUpperCase();paintT();}};
        const cht=()=>{const raw=thexEl.value.trim();const h=raw.startsWith('#')?raw:'#'+raw;if(/^#[0-9a-fA-F]{6}$/.test(h)){setT(h);commit();}else paintT();};
        thexEl.addEventListener('change',cht);
        const kdt=event=>{event.stopPropagation();if(event.key==='Enter'){cht();thexEl.blur();}};
        thexEl.addEventListener('keydown',kdt);
        moeCleanups.push(()=>{thexEl.removeEventListener('change',cht);thexEl.removeEventListener('keydown',kdt);});
        for(const h of ['#EDF2F7','#FFFFFF','#C0C0C0','#6EF53C','#F2C91C','#F2802A','#E23030','#E83AA8','#8A3AE8','#3DA8FF','#19D6C8','#000000']){
            const cell=document.createElement('div');cell.className='sw';cell.style.background=h;cell.title=h;
            const pick=event=>{setT(h);commit();consume(event);};
            cell.addEventListener('click',pick);moeCleanups.push(()=>cell.removeEventListener('click',pick));
            box.querySelector('.tpre').appendChild(cell);
        }
        const setM=(h,a,t)=>{
            if(t)setT(t);
            if(/^#[0-9a-fA-F]{6}$/.test(h))for(let i=0;i<3;i++)v[i]=parseInt(h.substr(1+2*i,2),16);
            if(Number.isFinite(a))v[3]=a;
            paintM();
        };
        let drag=-1;
        const fromEv=(i,event)=>{
            const rect=parts[i].track.getBoundingClientRect();
            const t=(event.clientX-rect.left)/Math.max(1,rect.width);
            v[i]=Math.max(R[i][0],Math.min(R[i][1],Math.round(R[i][0]+t*(R[i][1]-R[i][0]))));paintM();
        };
        ['R','G','B','L\u00e4bipaistmatus'].forEach((name,i)=>{
            const row=document.createElement('div');row.className='row';
            row.innerHTML='<div class="lab"></div><div class="track"><div class="knob"></div></div><div class="val"></div>';
            const labEl=row.querySelector('.lab');labEl.textContent=i===3?t('bg'):name;if(i===3){labEl.className='lab i18n';labEl.setAttribute('data-i','bg');}
            if(i<3)row.style.display='none';
            box.querySelector('.sl').appendChild(row);
            const track=row.querySelector('.track');
            parts.push({track,knob:row.querySelector('.knob'),val:row.querySelector('.val')});
            const begin=event=>{drag=i;fromEv(i,event);consume(event);};
            track.addEventListener('mousedown',begin);moeCleanups.push(()=>track.removeEventListener('mousedown',begin));
        });
        const mv=event=>{if(drag>=0)fromEv(drag,event);};
        const up=()=>{if(drag>=0){drag=-1;commit();}};
        window.addEventListener('mousemove',mv);window.addEventListener('mouseup',up,true);
        moeCleanups.push(()=>{window.removeEventListener('mousemove',mv);window.removeEventListener('mouseup',up,true);});
        const ch=()=>{const raw=hexEl.value.trim();const h=raw.startsWith('#')?raw:'#'+raw;if(/^#[0-9a-fA-F]{6}$/.test(h)){setM(h);commit();}else paintM();};
        hexEl.addEventListener('change',ch);
        const kd=event=>{event.stopPropagation();if(event.key==='Enter'){ch();hexEl.blur();}};
        hexEl.addEventListener('keydown',kd);
        moeCleanups.push(()=>{hexEl.removeEventListener('change',ch);hexEl.removeEventListener('keydown',kd);});
        for(const h of MOE_PRESETS){
            const cell=document.createElement('div');cell.className='sw';cell.style.background=h;cell.title=h;
            const pick=event=>{setM(h);commit();consume(event);};
            cell.addEventListener('click',pick);moeCleanups.push(()=>cell.removeEventListener('click',pick));
            box.querySelector('.bpre').appendChild(cell);
        }
        paintM();
        paintT();
        return {set:setM,box:box};
    }
    moeSec.garage=moeSection('garage','moeG','#0C131B',92);
    moeSec.battle=moeSection('battle','moeB','#0C131B',55);
    // ---- Sihik (reticle ring colour): RGB sliders + hex + presets. 'original' = no change. ----
    const page3=panel.querySelector('.page3');
    const reticle={hex:null};
    (function(){
        page3.innerHTML='<div class="title i18n" data-i="retTitle"></div><div class="sl"></div><div class="hexrow"><div class="now"></div><input class="hex" type="text" maxlength="7"><div class="capt i18n" data-i="retCapt"></div></div><div class="title thickt" style="margin-top:10rem"></div><div class="sl2"></div><div class="tsteps"></div><div class="title i18n" data-i="retStyleTitle" style="margin-top:10rem"></div><div class="rstyles"></div><div class="pre"></div><div class="cur"></div>';
        const v=[110,245,60];let original=true;let thick=0;let style=4;const boxes=[];
        const sl=page3.querySelector('.sl'),hexEl=page3.querySelector('.hex'),nowEl=page3.querySelector('.now'),pre=page3.querySelector('.pre'),curEl=page3.querySelector('.cur');
        const parts=[];
        const rstyles=page3.querySelector('.rstyles'),thickEl=page3.querySelector('.thickt'),tvEl={set textContent(v){thickEl.textContent=t('thickPre')+v+t('thickPost');}};let tparts=null;let tcells=[];
        const toHex=()=>'#'+v.map(x=>x.toString(16).padStart(2,'0')).join('').toUpperCase();
        const paintR=()=>{
            const h=toHex();nowEl.style.backgroundColor=original?'#6EF53C':h;
            if(document.activeElement!==hexEl)hexEl.value=original?'':h;
            parts.forEach((p2,i)=>{p2.knob.style.left=(v[i]/255*100)+'%';p2.val.textContent=String(v[i]);});
            curEl.textContent=original?t('sel')+t('c_original'):t('sel')+h;
            const col=original?'#6EF53C':h;
            const bw=(1+thick/10)*1.5+'rem';
            boxes.forEach((b,k)=>{
                if(k===3){b.ring.style.borderStyle='solid';b.ring.style.borderWidth=bw;b.ring.style.borderColor=col+' '+col+' #FF0000 #FF0000';}
                else{
                    b.ring.style.borderWidth='0rem';
                    const d=Math.max(3,Math.round((1+thick/10)*2.6));
                    b.dots.forEach((e,i)=>{const a=i/b.dots.length*2*Math.PI;e.style.width=d+'rem';e.style.height=d+'rem';e.style.borderRadius=d+'rem';e.style.left=(24+22*Math.cos(a)-d/2)+'rem';e.style.top=(24+22*Math.sin(a)-d/2)+'rem';e.style.backgroundColor=(k===0?'#000000':(k===1?'#FF0000':col));});
                    if(k>=0)b.dots.forEach((e,i)=>{e.style.backgroundColor=col;});
                }
                b.dot.style.backgroundColor=col;b.el.classList.toggle('on',style===k+1);
                b.name.textContent=t('st'+(k+1));b.desc.textContent=t('sd'+(k+1));
            });
            tvEl.textContent=String(thick);
            if(tparts)tparts.knob.style.left=(thick/59*100)+'%';tcells.forEach(x=>x[1].classList.toggle('on',x[0]===thick));
        };
        const commit=()=>change('reticle',{hex:original?'original':toHex(),thick:thick,style:style});
        reticle.relabel=paintR;
        reticle.setStyle=function(n){if(n>=1&&n<=4){style=n;paintR();}};
        reticle.setThick=function(n){thick=Math.max(0,Math.min(59,Math.round(n||0)));paintR();};
        reticle.set=function(h){
            if(h&&/^#[0-9a-fA-F]{6}$/.test(h)){for(let i=0;i<3;i++)v[i]=parseInt(h.substr(1+2*i,2),16);original=false;}
            else original=true;
            paintR();
        };
        let drag=-1;
        const fromEv=(i,event)=>{
            const rect=parts[i].track.getBoundingClientRect();
            const t=(event.clientX-rect.left)/Math.max(1,rect.width);
            v[i]=Math.max(0,Math.min(255,Math.round(t*255)));original=false;paintR();
        };
        ['R','G','B'].forEach((name,i)=>{
            const row=document.createElement('div');row.className='row';
            row.innerHTML='<div class="lab"></div><div class="track"><div class="knob"></div></div><div class="val"></div>';
            row.querySelector('.lab').textContent=name;sl.appendChild(row);
            const track=row.querySelector('.track');
            parts.push({track,knob:row.querySelector('.knob'),val:row.querySelector('.val')});
            const begin=event=>{drag=i;fromEv(i,event);consume(event);};
            track.addEventListener('mousedown',begin);moeCleanups.push(()=>track.removeEventListener('mousedown',begin));
        });
        const mv=event=>{if(drag>=0)fromEv(drag,event);};
        const up=()=>{if(drag>=0){drag=-1;commit();}};
        window.addEventListener('mousemove',mv);window.addEventListener('mouseup',up,true);
        moeCleanups.push(()=>{window.removeEventListener('mousemove',mv);window.removeEventListener('mouseup',up,true);});
        const ch=()=>{const raw=hexEl.value.trim();const h=raw.startsWith('#')?raw:'#'+raw;if(/^#[0-9a-fA-F]{6}$/.test(h)){reticle.set(h);commit();}else paintR();};
        hexEl.addEventListener('change',ch);
        const kd=event=>{event.stopPropagation();if(event.key==='Enter'){ch();hexEl.blur();}};
        hexEl.addEventListener('keydown',kd);
        moeCleanups.push(()=>{hexEl.removeEventListener('change',ch);hexEl.removeEventListener('keydown',kd);});
        const cells=[['original','c_original','#6EF53C']].concat(['#FFFFFF','#C0C0C0','#F2C91C','#F2802A','#E23030','#E83AA8','#8A3AE8','#3DA8FF','#19D6C8'].map(h=>[h,h,h]));
        for(const [h,label,col] of cells){
            const cell=document.createElement('div');cell.className='sw';cell.style.background=col;cell.title=h==='original'?t(label):label;if(h==='original')titleCells.push([cell,label]);
            if(h==='original')cell.textContent='';
            const pick=event=>{reticle.set(h==='original'?null:h);commit();consume(event);};
            cell.addEventListener('click',pick);moeCleanups.push(()=>cell.removeEventListener('click',pick));
            pre.appendChild(cell);
        }
        (function(){
            const row=document.createElement('div');row.className='row';
            row.innerHTML='<div class="lab">%</div><div class="track"><div class="knob"></div></div><div class="val"></div>';
            page3.querySelector('.sl2').appendChild(row);
            const track=row.querySelector('.track');
            tparts={knob:row.querySelector('.knob')};
            const tsEl=page3.querySelector('.tsteps');
            [0,10,15,20,25,30,40,59].forEach(n=>{
                const c2=document.createElement('div');c2.className='sw tst';c2.textContent=String(n);
                const pickT=event=>{thick=n;paintR();commit();consume(event);};
                c2.addEventListener('click',pickT);moeCleanups.push(()=>c2.removeEventListener('click',pickT));
                tsEl.appendChild(c2);tcells.push([n,c2]);
            });
            let td=false;
            const fromT=event=>{const rect=track.getBoundingClientRect();thick=Math.max(0,Math.min(59,Math.round((event.clientX-rect.left)/Math.max(1,rect.width)*59)));paintR();};
            const tb=event=>{td=true;fromT(event);consume(event);};
            const tm=event=>{if(td)fromT(event);};
            const tu=()=>{if(td){td=false;commit();}};
            track.addEventListener('mousedown',tb);window.addEventListener('mousemove',tm);window.addEventListener('mouseup',tu,true);
            moeCleanups.push(()=>{track.removeEventListener('mousedown',tb);window.removeEventListener('mousemove',tm);window.removeEventListener('mouseup',tu,true);});
        })();
        for(let k=0;k<4;k++){
            const el=document.createElement('div');el.className='rbox';
            el.innerHTML='<div class="rbmini"><div class="rbring"></div><div class="rbdot"></div></div><div class="rbname"></div><div class="rbdesc"></div>';
            const pickS=event=>{style=k+1;paintR();commit();consume(event);};
            el.addEventListener('click',pickS);moeCleanups.push(()=>el.removeEventListener('click',pickS));
            rstyles.appendChild(el);
            const dots=[];if(k<3){const rg=el.querySelector('.rbring');for(let i=0;i<20;i++){const e=document.createElement('div');e.style.position='absolute';rg.appendChild(e);dots.push(e);}}
            boxes.push({el:el,dots:dots,ring:el.querySelector('.rbring'),dot:el.querySelector('.rbdot'),name:el.querySelector('.rbname'),desc:el.querySelector('.rbdesc')});
        }
        paintR();
    })();
    // ---- MoE view: panel size, rows (saved as 'moe_view') ----
    const page4=document.createElement('div');page4.className='moev';page2.insertBefore(page4,page2.firstChild);
    const mv={scale:100,tgt:true,ch:true,comb:true,hold:true};
    const mvCleanups=[];
    page4.innerHTML='<div class="title i18n" data-i="tab4"></div><div class="vrow vsize"><span class="i18n vlab" data-i="vSize"></span><div class="vbtn vminus">-</div><div class="vval"></div><div class="vbtn vplus">+</div></div><div class="lab2 i18n" data-i="vRows"></div><div class="vrow vrows"><div class="vbox" data-k="ch">\u2713</div><span class="i18n vcl" data-i="vCh"></span><div class="vbox" data-k="comb">\u2713</div><span class="i18n vcl" data-i="vComb"></span><div class="vbox" data-k="hold">\u2713</div><span class="i18n vcl" data-i="vHold"></span><div class="vbox" data-k="tgt">\u2713</div><span class="i18n vcl" data-i="vTgt"></span></div><div class="vnote i18n" data-i="vNote"></div>';
    const vVal=page4.querySelector('.vval');
    function paintV(){
        vVal.textContent=mv.scale+'%';
        for(const el of page4.querySelectorAll('.vbox'))el.className=mv[el.getAttribute('data-k')]?'vbox':'vbox off';
    }
    function commitV(){change('moe_view',{scale:mv.scale,tgt:mv.tgt,ch:mv.ch,comb:mv.comb,hold:mv.hold});paintV();}
    {
        const sc=d=>event=>{mv.scale=Math.max(80,Math.min(140,mv.scale+d));commitV();consume(event);};
        const m=page4.querySelector('.vminus'),pl=page4.querySelector('.vplus'),fm=sc(-10),fp=sc(10);
        m.addEventListener('click',fm);pl.addEventListener('click',fp);mvCleanups.push(()=>{m.removeEventListener('click',fm);pl.removeEventListener('click',fp);});
        for(const el of page4.querySelectorAll('.vbox')){const fn=event=>{const k=el.getAttribute('data-k');mv[k]=!mv[k];commitV();consume(event);};el.addEventListener('click',fn);mvCleanups.push(()=>el.removeEventListener('click',fn));}
    }
    function setV(v){
        if(!v)return;
        if(Number.isFinite(v.scale))mv.scale=Math.max(80,Math.min(140,Math.round(v.scale/10)*10));
        for(const k of ['ch','comb','hold','tgt'])if(typeof v[k]==='boolean')mv[k]=v[k];
        paintV();
    }
    paintV();
    const tabEls=[...panel.querySelectorAll('.tab')];
    const pg1=panel.querySelector('.page1');
    function showPage(which){
        pg1.style.display=which==='1'?'block':'none';page2.style.display=which==='2'?'block':'none';page3.style.display=which==='3'?'block':'none';
        tabEls.forEach(x=>{x.className=x.getAttribute('data-p')===which?'tab on':'tab';});
    }
    const tabHandlers=tabEls.map(tb=>{
        const fn=event=>{showPage(tb.getAttribute('data-p'));consume(event);};
        tb.addEventListener('click',fn);return [tb,fn];
    });
    // sections of modules that are not installed are hidden
    let HAVE={logo:true,marker:true,moeGarage:true,moeBattle:true,reticle:false};
    const logoBlock=panel.querySelector('.logoblock'),markerSect=panel.querySelector('.markersect');
    function applyHave(){
        logoBlock.style.display=HAVE.logo?'block':'none';
        markerSect.style.display=HAVE.marker?'block':'none';
        markerSect.style.marginTop=HAVE.logo?'16rem':'0';markerSect.style.borderTop=HAVE.logo?'1rem solid #5b5646':'none';markerSect.style.paddingTop=HAVE.logo?'12rem':'0';
        if(moeSec.garage)moeSec.garage.box.style.display=HAVE.moeGarage?'block':'none';
        if(moeSec.battle)moeSec.battle.box.style.display=HAVE.moeBattle?'block':'none';
        page4.style.display=(HAVE.moeGarage||HAVE.moeBattle)?'block':'none';
        const show={'1':HAVE.logo||HAVE.marker,'2':HAVE.moeGarage||HAVE.moeBattle,'3':!!HAVE.reticle};
        tabEls.forEach(x=>{x.style.display=show[x.getAttribute('data-p')]?'':'none';});
        const on=tabEls.find(x=>x.className==='tab on');
        if(!on||!show[on.getAttribute('data-p')])showPage(show['1']?'1':(show['2']?'2':(show['3']?'3':'1')));
    }
    // language: texts follow the chosen language (buttons in the title bar, saved at once)
    const langBox=panel.querySelector('.langs');
    const langBtns=LANGS.map(code=>{
        const b=document.createElement('button');b.type='button';b.className='lg';b.textContent=code.toUpperCase();
        const fn=event=>{if(LANG!==code){LANG=code;applyTexts();change('lang',{lang:code});}consume(event);};
        b.addEventListener('click',fn);langBox.appendChild(b);return [code,b,fn];
    });
    function applyTexts(){
        for(const el of panel.querySelectorAll('.i18n'))el.textContent=t(el.getAttribute('data-i'));
        for(const el of panel.querySelectorAll('.i18nt'))el.title=t(el.getAttribute('data-it'));
        for(const [cell,key] of titleCells)cell.title=t(key);
        for(const [code,b] of langBtns)b.className=code===LANG?'lg on':'lg';
        mark(curLogo);
        if(reticle.relabel)reticle.relabel();
        stateEl.textContent=stateKey?t(stateKey):'';
    }
    applyTexts();applyHave();
    const doSave=event=>{
        consume(event);
        if(saving||Object.keys(pending).length===0)return;
        saving=true;refreshSave();
        send({action:'save',changes:JSON.stringify(pending)});setState('saving');
    };
    saveBtn.addEventListener('click',doSave);
    refreshSave();
    paint();
    const close=panel.querySelector('.close');
    function shut(event){send({action:'close'});consume(event);}
    function down(event){event.stopPropagation();}
    close.addEventListener('click',shut);
    panel.addEventListener('mousedown',down);panel.addEventListener('mouseup',down);
    document.head.appendChild(style);document.body.appendChild(panel);
    read();
    return {dispose(){
        engine.off('viewEnv.onDataChanged',read);
        viewEnv.removeDataChangedCallback(subscription,0);
        timers.forEach(id=>window.clearTimeout(id));
        for(const [cell,fn] of listeners)cell.removeEventListener('click',fn);
        window.removeEventListener('mousemove',onMove);window.removeEventListener('mouseup',onUp,true);
        for(const [el,fn] of trackListeners)el.removeEventListener('mousedown',fn);
        for(const [el,fn] of presetListeners)el.removeEventListener('click',fn);
        saveBtn.removeEventListener('click',doSave);
        moeCleanups.forEach(fn=>fn());mvCleanups.forEach(fn=>fn());
        for(const [tb,fn] of tabHandlers)tb.removeEventListener('click',fn);
        for(const [code,b,fn] of langBtns)b.removeEventListener('click',fn);
        close.removeEventListener('click',shut);
        panel.removeEventListener('mousedown',down);panel.removeEventListener('mouseup',down);
        panel.remove();style.remove();
    }};
}});
