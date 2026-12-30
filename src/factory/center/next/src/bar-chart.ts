// One series as bars with Apache ECharts (ADR-0028), a script of its own that only a screen with a chart loads. One hue, since there
// is one series; the tooltip is drawn on the canvas, because its other form writes inline styles, which the CSP refuses.
import {BarChart} from 'echarts/charts'
import {GridComponent,TooltipComponent} from 'echarts/components'
import {init,use} from 'echarts/core'
import {CanvasRenderer} from 'echarts/renderers'
import type {Paint} from './Drawing'

use([BarChart,GridComponent,TooltipComponent,CanvasRenderer])

export const paint = (bars:{name:string, value:number, about:string}[], unit:string):Paint => (container,{text,dim,line,panel,chosen,mono}) => {
  const chart = init(container), letters = {color:dim, fontFamily:mono, fontSize:11}
  chart.setOption({
    animation:false,
    grid:{left:56, right:16, top:32, bottom:32},
    xAxis:{type:'category', data:bars.map(bar => bar.name), axisLabel:letters, axisTick:{show:false}, axisLine:{lineStyle:{color:line}}},
    yAxis:{type:'value', name:unit, nameTextStyle:letters, axisLabel:letters, splitLine:{lineStyle:{color:line, opacity:.35}}},
    tooltip:{trigger:'axis', axisPointer:{type:'shadow'}, renderMode:'richText', backgroundColor:panel, borderColor:line, textStyle:{color:text, fontFamily:mono, fontSize:12},
      formatter:(found:unknown) => bars[(found as {dataIndex:number}[])[0].dataIndex].about},
    series:[{type:'bar', data:bars.map(bar => bar.value), barMaxWidth:24, barCategoryGap:'30%', itemStyle:{color:chosen, borderRadius:[4,4,0,0]}}]
  })
  const size = new ResizeObserver(() => chart.resize())
  size.observe(container)
  return () => { size.disconnect(); chart.dispose() }
}
