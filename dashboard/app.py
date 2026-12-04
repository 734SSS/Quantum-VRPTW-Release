"""Portable Streamlit presentation. Recorded, live and teaching views are explicit."""
from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import pandas as pd
import plotly.express as px
import streamlit as st
from project_data import Paths,load_bundle,read_json,qaoa_frame,source_functions,clock,clock_seconds,truth
from qubo_core import SmallQubo,SAMPLES
from operations import run_action
import charts

PAGES=['Ana Sayfa','Proje Yapısı','Rolling Horizon','Canlı QUBO Demosu','QAOA Deneyleri','Araç Rotaları','Bağımsız Doğrulama','Yöntem Karşılaştırması','Hocanın Soruları']
NOTES=['Final planı klasik global destroy-and-repair üretti; kazanan RH QUBO çağrısı 0.','Yalnız gerekli yazılım, veri, küçük sonuç özetleri ve testler bulunuyor.','Her bit, klasik olarak uygunluğu denetlenmiş bir rota hareketini seçer.','Düşük yerel enerji, bütün VRPTW için küresel optimum veya geçerlilik kanıtı değildir.','626 kayıt 248 eğitim, 342 sabit açı değerlendirmesi ve 36 klasik kontroldür.','Delivery yükü depodan gelir; pickup ziyareti yükü artırır.','Buton ham orijinal CSV ile gerçek bağımsız kontrol çalıştırır.','Kapsamı ve bütçesi farklı sonuçları eşit koşullu üstünlük deneyi gibi okumayın.','Kısa cevapları yeni paketteki kaynaklarla destekleyin; AI servisi kullanılmaz.']

def fmt(v,d=5):return f'{float(v):,.{d}f}'.translate(str.maketrans({',':'.','.':','}))
def fig(x,key):st.plotly_chart(x,width='stretch',key=key,config={'displaylogo':False})
def label(kind,text):st.caption(kind+' · '+text)
def source(b,*keys):
 if st.session_state.get('presentation',False):return
 with st.expander('Kaynak dosyaları'):
  for key in keys:st.code(b['files'][key].relative_to(b['paths'].root).as_posix(),language=None)

def command(b,action):
 title='Final Rotayı Doğrula' if action=='verify' else 'Gerçek QUBO Testini Çalıştır'
 if st.button(title,key='execute_'+action,type='primary'):
  with st.spinner('Yeni çıktı klasöründe mevcut hesaplama çalışıyor…'):st.session_state['live_'+action]=run_action(b['paths'],action)
 result=st.session_state.get('live_'+action)
 if result is None:st.info('Bu oturumda test henüz çalıştırılmadı. Kayıtlı rapor canlı başarı yerine kullanılmaz.');return None
 if result['success']:st.success('Gerçek komut ve bağımsız kontrol başarılı; kaynak dosyalar değişmedi.')
 else:st.error('Gerçek hata: '+str(result['error']))
 st.caption(f"Bu koşu: {result['seconds']:.3f} saniye. Çıktılar yalnız runs/ altında.")
 with st.expander('Bu çalıştırmanın ayrıntıları'):st.json(result)
 return result

def home(b):
 s=b['summary'];label('KAYITLI SONUÇ + CSV HESABI','Yeni optimizasyon başlatılmaz.')
 for labels,values in [(['Final hibrit çözüm','Aktif araç','Toplam müşteri'],[fmt(s['km'])+' km',s['vehicles'],s['customers']]),(['Raporlanan ihlal','OR-Tools referansı','Final fark'],[s['violations'],fmt(s['reference_km'])+' km',fmt(s['gap'])+' km'])]:
  for col,name,value in zip(st.columns(3),labels,values):col.metric(name,value)
 with st.container(border=True):st.markdown('**Final üretici: klasik global destroy-and-repair.**');st.write(f"Kazanan koşuda {s['winning_qubo_calls']} RH QUBO çağrısı; ek RH kazancı {s['winning_rh_gain']} km.")
 fig(charts.home_comparison(b),'home');st.caption('Aynı fiziksel problem, farklı arama bütçeleri. Yalnız geçerli 47 müşterili planlar gösterilir; eşit süreli üstünlük deneyi değildir.')
 st.write('33 delivery + 14 pickup; en fazla 7 araç; 37.000 lbs; 08.00–16.00. Asimetrik mesafe ve seyahat matrisleri ayrı kullanılır. Batarya/şarj kısıtı yoktur.')
 source(b,'routes','audit','reference','parameters')

def project(b):
 label('SALT OKUNUR KOD','Eski sunum ve araştırma arşivleri bu sürüme taşınmadı.')
 descriptions={'src':'Atama/sıralama QUBO, klasik referans, dinamik kurucu, pencere iyileştirmesi, QAOA ve bağımsız doğrulayıcılar.','data':'Gerekli orijinal/temiz CSV, CC0 veri kökeni, yapılandırma ve 12 gerçek küçük QUBO.','dashboard':'Bu Streamlit arayüzünün kaynakları.','results':'Final plan ve küçük kayıtlı CSV/JSON karşılaştırma özetleri.','scripts':'Taşınabilir komut satırı girişleri ve veri hazırlama.','tests':'Matematik, veri ve arayüz regresyon kontrolleri.'}
 selected=st.radio('Klasör',list(descriptions),horizontal=True,key='folder');st.write(descriptions[selected]);folder=b['paths'].root/selected;st.code('\n'.join(p.relative_to(folder).as_posix() for p in sorted(folder.rglob('*')) if p.is_file() and '__pycache__' not in p.parts)[:14000],language=None)
 files=sorted((b['paths'].root/'src').rglob('*.py'));p=st.selectbox('Kaynak dosyası',files,format_func=lambda p:p.relative_to(b['paths'].root).as_posix(),key='code');text=p.read_text(encoding='utf-8');st.dataframe(pd.DataFrame(source_functions(text)),hide_index=True,width='stretch');st.code(text,language='python',line_numbers=True)

def rolling(b):
 label('ÖĞRETİCİ GÖRSELLEŞTİRME','Gerçek final çizelgesinde pencere üyeliği gösterilir; rota yeniden optimize edilmez.')
 with st.expander('Geleneksel atama ve sıralama'):
  st.latex(r'x_{ik} \rightarrow \text{sabit gruplar} \rightarrow y_{ip},T_p,W_p');st.write('Atama: 553 bit (329 atama + 224 slack). En büyük tek tam zaman sıralama modeli: 1471 bit. Düşük atama enerjisi tam rota uygunluğu değildir.')
 H=st.selectbox('Ufuk (saniye)',[1500,3000],index=1,key='horizon');positions=list(range(0,28800,H//2));w=st.slider('Pencere',0,len(positions)-1,0,key='window_'+str(H));left=positions[w];right=min(28800,left+H)
 schedule=b['schedule'];starts=schedule['service_start'].map(clock_seconds);active=schedule[(starts>=left)&((starts<right)|((right==28800)&(starts<=right)))]
 c=st.columns(3);c[0].metric('Ortak havuz',47);c[1].metric('Bölgedeki müşteri',len(active));c[2].metric('Kaydırma',str(H//2)+' s');fig(charts.timeline(b,window=(left,right)),'rolling_timeline')
 st.caption('Üyelik: mevcut hizmet başlangıcı [sol, sağ) içinde; vardiya sonu dahil. Gerçek zamanda kalan talep sayacı değildir.')
 for col,title,text in zip(st.columns(5),['Havuz','Uygunluk','QUBO','Rota yaması','Doğrulama'],['Bilinen müşteriler','Zaman, yük, backhaul','Bit = hazır hareket','Çatışmasız hareketler','Tam rota hesabı']):
  with col:st.markdown('**'+title+'**');st.caption(text)
 st.dataframe(active,hide_index=True,width='stretch');source(b,'schedule','resources')

def qubo(b):
 label('GERÇEK YEREL QUBO','Bit enerjisi tam aritmetik ile yeniden hesaplanır.')
 name=st.selectbox('Gerçek örnek',SAMPLES,key='sample');m=SmallQubo.load(b['paths'],name);bits=[]
 for i,col in enumerate(st.columns(len(m.order))):
  with col:bits.append(int(st.checkbox(f'z{i}',key=name+'_'+str(i))))
 energy=m.energy(bits);c=st.columns(3);c[0].metric('Enerji',fmt(energy['total'],2));c[1].metric('Karesel ceza',fmt(energy['quadratic'],2));c[2].metric('Çatışma',m.conflicts(bits));st.latex(m.formula());fig(charts.energy_states(m,bits),'energy')
 st.caption('Enerji = yerel mesafe değişimi + çatışma cezası. Elektrik tüketimi veya bütün filonun km değeri değildir. Qiskit etiketinde bit sırası terstir.')
 with st.expander('Katsayılar ve bütün bit dizileri'):
  st.write('Sabit terim:',str(m.offset));st.dataframe(pd.DataFrame([dict(variable=v,linear=str(c)) for v,c in zip(m.order,m.linear)]),hide_index=True);st.dataframe(pd.DataFrame([dict(i=i,j=j,coefficient=str(c)) for (i,j),c in m.quadratic.items()]),hide_index=True);st.dataframe(pd.DataFrame([{k:str(v) if k=='energy_fraction' else v for k,v in r.items()} for r in m.states()]),hide_index=True,width='stretch')
 st.subheader('Gerçek küçük test');st.caption('Ayrı komut gerçek 4 bitlik örneği exact ve SA ile değerlendirir; kendi kayıtlı rota bağlamını ham CSV ile doğrular. Üstte seçilen görsel örnekten bağımsız, sabit ve belgelenmiş bir demo komutudur.')
 result=command(b,'demo')
 if result and result['success']:
  r=result['result'];st.dataframe(pd.DataFrame([dict(method='Exact',energy=r['exact_energy'],gap=0),dict(method='SA',energy=r['SA_energy'],gap=r['SA_gap'])]),hide_index=True,width='stretch');st.write('Bit:',r['n'],'· Tam durum:',r['states'],'· Bağlam doğrulaması:',r['exact_context_validation']['valid']);st.caption('Yerel eski rota bağlamı final beş araçlık plan değildir.')

def qaoa(b):
 label('626 KAYITLI STATİK DENEY','Gerçek donanım veya bu sayfada canlı QAOA optimizasyonu yoktur.')
 df=qaoa_frame(b);c=st.columns(4)
 for col,name,value in zip(c,['Statik kayıt','QAOA eğitimi','Sabit açı değerlendirmesi','Klasik kontrol'],[len(df),sum(df['group'].isin(['ideal','finite_training','noisy_training'])),sum(df['group'].isin(['fixed_shots','noisy_fixed'])),sum(df['group']=='classical')]):col.metric(name,int(value))
 a,c,d,e=st.columns(4)
 with a:groups=st.multiselect('Grup',sorted(df['group'].unique()),default=['ideal'],key='groups')
 with c:ps=st.multiselect('p',[1,2,3],default=[1,2,3],key='ps')
 with d:opts=st.multiselect('Optimizer',['COBYLA','SPSA'],default=['COBYLA','SPSA'],key='optimizers')
 with e:band=st.slider('Kübit aralığı',3,16,(3,16),key='qubits')
 f=df[df['group'].isin(groups)&df['n'].between(*band)];f=f[((f['optimizer'].isin(opts))&f['p'].isin(ps))|(f['group']=='classical')];st.caption(f'Filtrelenen kayıt: {len(f)}. Farklı grup süreleri eşit bütçeli hız karşılaştırması değildir.')
 t1,t2,t3,t4,t5=st.tabs(['Optimum olasılığı','Süre / devre','SA / Exact','Kayıtlar','Gerçek QUBO devresi'])
 with t1:
  q=f.dropna(subset=['true_optimum_probability'])
  if len(q):
   p=px.scatter(q,x='n',y='true_optimum_probability',color='optimizer',symbol='p',facet_col='group',facet_col_wrap=2,hover_data=['sample','seed']);p.update_yaxes(tickformat='.0%');fig(charts.style(p,460),'q_prob')
  st.caption('Bütün eş-optimumların tek-shot olasılıkları toplanır. Eksik değer sıfıra çevrilmez.')
 with t2:
  if len(f):fig(charts.style(px.scatter(f,x='n',y='total_seconds',color='group',symbol='optimizer',hover_data=['sample','p']),360),'q_time')
  q=f.dropna(subset=['basis_depth','basis_2q'])
  if len(q):fig(charts.style(px.scatter(q,x='n',y='basis_depth',color='p',size='basis_2q',hover_data=['sample','optimizer']),360),'q_depth')
 with t3:
  q=df[(df['group']=='classical')&df['n'].between(*band)];st.dataframe(q[['sample','n','optimizer','seed','sampled_optimum_probability','sampled_valid_probability','total_seconds']],hide_index=True,width='stretch');st.caption('Exact deterministik optimum seçimi, SA ampirik read frekansı ve QAOA teorik dağılım olasılığı ayrı ölçümlerdir.')
 with t4:st.dataframe(f,hide_index=True,width='stretch')
 with t5:
  from quantum_vrptw.qaoa.model import Model
  from quantum_vrptw.qaoa.circuits import circuit,gate_stats
  m=Model(b['paths'].root/'data/qubo_samples'/SAMPLES[1]);qc,_=circuit(m,1);st.code(str(qc.draw(output='text',fold=100)),language=None);st.json(gate_stats(qc));st.caption('Gerçek kayıtlı 4 bitlik QUBO’dan aynı QAOA devre kurucusu ile oluşturulur. Devre oluşturma eğitim veya donanım çalışması değildir; eski QPY/shot arşivi gerekmez.')
 source(b,'qaoa')

def routes(b):
 label('KAYITLI FİNAL PLAN','Koordinat uydurulmaz. Grafikler ziyaret sırası ve gerçek zaman çizelgesidir.')
 vehicle=st.selectbox('Aktif araç',b['vehicles']['vehicle_id'].astype(int).tolist(),key='vehicle');v=b['vehicles'].set_index('vehicle_id').loc[vehicle];c=st.columns(4)
 for col,name,value in zip(c,['Mesafe','Başlangıç delivery yükü','En yüksek yük','Depoya dönüş'],[fmt(v['distance_metres']/1000)+' km',str(int(v['initial_load_lbs']))+' lbs',str(int(v['peak_load_lbs']))+' lbs',v['return_time']]):col.metric(name,value)
 fig(charts.visit_order(b,vehicle),'visits');fig(charts.timeline(b,vehicle=vehicle),'timeline');fig(charts.loads(b,vehicle),'loads');st.dataframe(b['routes'][b['routes']['vehicle_id']==vehicle],hide_index=True,width='stretch')
 with st.expander('Müşteri Arr–Due pencereleri'):fig(charts.customer_windows(b,vehicle),'windows');st.caption('Due hizmet başlangıcını sınırlar; hizmet bitişi ayrıca vardiyaya sığmalıdır.')
 source(b,'routes','vehicles','schedule')

def validation(b):
 label('CANLI BAĞIMSIZ HAM VERİ HESABI','Rota üreticisi ve optimizasyon çağrılmadan yük, zaman ve mesafe baştan hesaplanır.')
 r=command(b,'verify')
 if r and r['result']:
  a=r['result'];c=st.columns(4)
  for col,name,key in zip(c,['Müşteri','Aktif araç','Toplam km','İhlal'],['visited_customers','active_vehicles','total_distance_km','violation_count']):col.metric(name,a.get(key,'—'))
  st.dataframe(pd.DataFrame([dict(check=k,passed=v['passed'],violations='; '.join(v['violations'])) for k,v in a.get('checks',{}).items()]),hide_index=True,width='stretch')
  if r['success']:st.dataframe(pd.read_csv(Path(r['output'])/'vehicle_validation.csv'),hide_index=True,width='stretch')
 st.caption('47 tekil müşteri, başlangıç ve her ziyaret yükü, 37.000 lbs, Arr–Due, hizmet/seyahat/bekleme, backhaul ve 16.00 dönüşü kontrol edilir.')

def comparison(b):
 label('KAYITLI SONUÇLAR','Atama enerjisi, altküme ve geçersiz rota tam filo sıralamasına alınmaz.')
 a,c,d=st.tabs(['Geleneksel QUBO','Rolling Horizon / karar motorları','OR-Tools'])
 with a:
  st.write('553 bit atama; kapasite/slack ceza bariyerleri; sabit atamada tam zaman uyumsuzluğu. En büyük tek tam zaman sıralama 1471 bit.');m=b['raw']['comparisons'];st.dataframe(m[m['stage'].str.startswith('3')],hide_index=True,width='stretch');st.dataframe(b['raw']['resources'],hide_index=True,width='stretch')
 with c:fig(charts.home_comparison(b),'comparison');st.dataframe(b['raw']['factorial'],hide_index=True,width='stretch');st.caption('2×2 ufuk/aday deneyleri aynı başlangıç ve hareket üreticisindedir. Final global yeniden atama ayrı klasik katkıdır.')
 with d:
  f=b['raw']['reference'];st.write('Geçerli koşular');st.dataframe(f[f['validation_passed'].map(truth)],hide_index=True,width='stretch');st.write('Başarısız/çözümsüz koşular ayrı');st.dataframe(f[~f['validation_passed'].map(truth)],hide_index=True,width='stretch');st.caption('Zaman aşımı uygulanamazlık kanıtı, solver success küresel optimum kanıtı değildir.')
 source(b,'comparisons','factorial','reference')

def questions(b):
 label('KAYNAKLI SABİT CEVAPLAR','Yeni cevap üreten bir servis kullanılmaz.')
 q=read_json(b['paths'].app/'faq.json');search=st.text_input('Sorularda ara',key='faq_search')
 for r in q:
  if search.casefold() not in (r['question']+' '+r['short']).casefold():continue
  with st.expander(r['question']):
   st.write(r['short'])
   with st.expander('Ayrıntılı teknik açıklama'):st.write(r['detail']);st.caption(r['source']);st.caption(r['evidence'])

def main():
 st.set_page_config(page_title='Quantum-VRPTW',page_icon='◈',layout='wide',initial_sidebar_state='auto')
 st.markdown('<style>.block-container{max-width:1440px;padding-top:3.2rem;}h1{font-size:2.2rem;letter-spacing:-.03em;}[data-testid="stMetric"]{background:white;border:1px solid #dfe8ed;border-radius:12px;padding:16px;}[data-testid="stMetricValue"]{color:#18394d;white-space:normal;overflow:visible;overflow-wrap:anywhere;}@media(max-width:850px){[data-testid="stHorizontalBlock"]{flex-wrap:wrap;}[data-testid="stColumn"]{min-width:min(240px,100%)!important;flex:1 1 240px!important;}}</style>',unsafe_allow_html=True)
 try:b=load_bundle(Paths.discover())
 except Exception as exc:st.error('Veri yükleme hatası: '+str(exc));st.stop()
 with st.sidebar:
  st.markdown('### ◈ Quantum-VRPTW');st.caption('PORTABLE GITHUB RELEASE');presentation=st.toggle('Sunum Modu',key='presentation');pages=[p for p in PAGES if not presentation or p!='Proje Yapısı']
  if st.session_state.get('page') not in pages:st.session_state['page']='Ana Sayfa'
  page=st.radio('Anlatım sırası',pages,key='page');st.caption('Kaynaklar salt okunur. Yeni çıktılar runs/ altında.')
 if presentation:st.markdown('<style>.block-container{font-size:1.12rem;}h1{font-size:2.5rem;}[data-testid="stToolbar"]{visibility:hidden;}</style>',unsafe_allow_html=True)
 st.title('Quantum-VRPTW — Rolling Horizon Dynamic QUBO Optimization' if page=='Ana Sayfa' else page);st.info('Konuşma notu · '+NOTES[PAGES.index(page)])
 funcs=[home,project,rolling,qubo,qaoa,routes,validation,comparison,questions]
 try:funcs[PAGES.index(page)](b)
 except Exception as exc:st.error('Gerçek görünüm hatası: '+str(exc))
 st.divider();index=pages.index(page)
 def go(delta):st.session_state['page']=pages[index+delta]
 c=st.columns([1,2,1]);c[0].button('← Önceki',on_click=go,args=(-1,),disabled=index==0,key='previous');c[1].caption(f'{index+1}/{len(pages)} · Kayıt / gerçek hesaplama / öğretici görünüm ayrımı korunur.');c[2].button('Sonraki →',on_click=go,args=(1,),disabled=index==len(pages)-1,key='next')

if __name__=='__main__':main()
