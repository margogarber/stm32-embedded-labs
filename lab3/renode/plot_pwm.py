# Малюнок traces/lab3_pwm_overview.png з VCD. Запуск з теки lab3: python3 renode/plot_pwm.py
import sys, matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
sys.argv=['x','traces/lab3_pwm.vcd']
exec(open('renode/pwm_check.py').read().split("names, edges = read_vcd")[0])
names, edges = read_vcd('traces/lab3_pwm.vcd')
cols={'LED_GREEN_PD12_CH1':'#2ca02c','LED_ORANGE_PD13_CH2':'#ff7f0e','LED_RED_PD14_CH3':'#d62728','LED_BLUE_PD15_CH4':'#1f77b4'}
duty={'LED_GREEN_PD12_CH1':'85 %','LED_ORANGE_PD13_CH2':'88 %','LED_RED_PD14_CH3':'41 %','LED_BLUE_PD15_CH4':'50 %'}
end=20e-3
def wave(ev):
    xs,ys=[0],[0]
    for t,v in ev:
        xs+= [t,t]; ys+=[ys[-1],v]
    xs.append(end); ys.append(ys[-1]); return xs,ys
keys=list(names)
fig,axs=plt.subplots(2,1,figsize=(14,8.4))
rises=[t for t,v in edges[keys[0]] if v==1]
t0=rises[3]; T=rises[4]-rises[3]
for ax,(a,b),ttl in [(axs[0],(0,1.2e-3),'Перші 1,2 мс: старт таймера на 224,8 мкс і п\'ять періодів'),
                     (axs[1],(t0-0.1*T,t0+1.1*T),'Один період ШІМ: фронти вмикання спільні, вимикання на CCR1..CCR4')]:
    for i,k in enumerate(keys):
        xs,ys=wave(edges[k]); base=(len(keys)-1-i)*1.5
        X=[x*1e6 for x in xs]; Y=[base+y for y in ys]
        ax.plot(X,Y,color=cols[names[k]],lw=1.4,drawstyle='default')
        ax.fill_between(X,base,Y,color=cols[names[k]],alpha=0.25,step=None)
    ax.set_yticks([(len(keys)-1-i)*1.5+0.5 for i in range(len(keys))])
    ax.set_yticklabels(['%s  %s'%(names[k],duty[names[k]]) for k in keys])
    ax.set_xlim(a*1e6,b*1e6); ax.set_ylim(-0.3,len(keys)*1.5)
    ax.grid(axis='x',alpha=0.3); ax.set_xlabel('час, мкс (віртуальний час Renode)'); ax.set_title(ttl,loc='left',fontsize=11)
ax=axs[1]
for i,k in enumerate(keys):
    f=next(t for t,v in edges[k] if v==0 and t>t0)
    base=(len(keys)-1-i)*1.5
    ax.annotate('%.2f мкс'%((f-t0)*1e6),xy=(f*1e6,base+0.5),xytext=(4,0),textcoords='offset points',fontsize=9,va='center')
ax.axvline(t0*1e6,color='k',ls='--',lw=0.8); ax.axvline((t0+T)*1e6,color='k',ls='--',lw=0.8)
ax.text((t0+T/2)*1e6,len(keys)*1.5-0.15,'T = %.3f мкс, f = %.2f Гц'%(T*1e6,1/T),ha='center',va='top',fontsize=10)
fig.suptitle('Lab3, ІА-з41 Гарбєр М.О., варіант 4: TIM4 PWM1 на PD12..PD15 (Renode 1.16.1)',fontsize=13)
fig.tight_layout(); fig.savefig('traces/lab3_pwm_overview.png',dpi=100)
print('ok',T*1e6)
