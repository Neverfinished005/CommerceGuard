"""Generate a portable Tableau workbook with an embedded CSV snapshot."""
from xml.etree import ElementTree as ET
from zipfile import ZipFile, ZIP_DEFLATED
import pandas as pd


def package(out):
    queue = pd.read_csv(out/'Queue.csv')
    view = pd.DataFrame(dict(Month=queue.purchase_date.str[:7], Order=queue.order_id,
                             Result=queue.result, Priority=queue.priority,
                             Cases=1, Gap=queue.gap_brl.abs()))
    columns = ''
    declarations = ''
    instances = ''
    for i, key in enumerate(view):
        kind = 'string' if i < 3 else ('real' if key == 'Gap' else 'integer')
        role, typ, agg, prefix, suffix = (('dimension','nominal','None','none','nk') if i < 3
                                          else ('measure','quantitative','Sum','sum','qk'))
        columns += f'<column datatype="{kind}" name="{key}" ordinal="{i}"/>'
        declarations += f'<column datatype="{kind}" name="[{key}]" role="{role}" type="{typ}"/>'
        instances += f'<column-instance column="[{key}]" derivation="{agg}" name="[{prefix}:{key}:{suffix}]" pivot="key" type="{typ}"/>'

    def sheet(name, rows, measure, mark):
        return f"""<worksheet name="{name}"><table><view>
        <datasources><datasource caption="Review queue" name="queue"/></datasources>
        <datasource-dependencies datasource="queue">{declarations}{instances}</datasource-dependencies>
        <aggregation value="true"/></view><style/><panes><pane><view><breakdown value="auto"/></view>
        <mark class="{mark}"/><encodings><color column="[queue].[none:Result:nk]"/></encodings>
        </pane></panes><rows>{rows}</rows><cols>[queue].[sum:{measure}:qk]</cols></table></worksheet>"""

    def worksheet_window(name):
        return f"""<window class="worksheet" name="{name}">
        <cards>
          <edge name="left"><strip size="180">
            <card type="pages"/><card type="filters"/><card type="marks"/>
          </strip></edge>
          <edge name="top">
            <strip size="2147483647"><card type="columns"/></strip>
            <strip size="2147483647"><card type="rows"/></strip>
            <strip size="2147483647"><card type="title"/></strip>
          </edge>
          <edge name="right"><strip size="180">
            <card pane-specification-id="0" param="[queue].[none:Result:nk]" type="color"/>
          </strip></edge>
        </cards></window>"""

    # Target the installed Tableau Public 2026.3.2 build and its 18.1 workbook format.
    xml = f"""<?xml version="1.0" encoding="utf-8"?>
    <workbook original-version="18.1" version="18.1" source-platform="mac" source-build="2026.3.2 (20263.26.1120.1648)">
    <preferences/><datasources><datasource caption="Review queue" inline="true" name="queue" version="18.1">
    <connection class="textscan" directory="Data" filename="Cases.csv" header="yes" separator="," textqualifier="&quot;">
    <relation name="Cases" table="[Cases#csv]" type="table"><columns header="yes" separator=",">{columns}</columns></relation>
    </connection>{declarations}</datasource></datasources>
    <actions><action caption="Inspect selected month" name="[Action1]">
    <activation auto-clear="true" type="on-select"/>
    <source dashboard="Investigation" worksheet="Monthly cases" type="sheet"/>
    <link caption="Inspect selected month" delimiter="," escape="\\" expression="tsl:Investigation?%5Bqueue%5D.%5BMonth%5D~s0=&lt;[Month]~na&gt;" include-null="true" multi-select="true" url-escape="true"/>
    <command command="tsc:tsl-filter"><param name="exclude" value="Monthly cases"/>
    <param name="target" value="Investigation"/>
    </command></action></actions>
    <worksheets>{sheet('Monthly cases','[queue].[none:Month:nk]','Cases','Bar')}
    {sheet('Order priority','([queue].[none:Month:nk] / [queue].[none:Order:nk])','Priority','Bar')}</worksheets>
    <dashboards><dashboard name="Investigation"><layout-options><title><formatted-text><run bold="true" fontsize="18" fontcolor="#102f42">CommerceGuard  /  Select a month to review order priorities</run></formatted-text></title></layout-options><style/><size maxheight="820" maxwidth="1280" minheight="820" minwidth="1280"/>
    <zones><zone h="100000" id="1" type-v2="layout-basic" w="100000" x="0" y="0">
    <zone h="6500" id="4" type-v2="title" w="100000" x="0" y="0"/>
    <zone h="93500" id="2" name="Monthly cases" w="42000" x="0" y="6500"/>
    <zone h="93500" id="3" name="Order priority" w="58000" x="42000" y="6500"/>
    </zone></zones></dashboard></dashboards>
    <windows><window class="dashboard" maximized="true" name="Investigation">
    <viewpoints><viewpoint name="Monthly cases"><zoom type="entire-view"/></viewpoint>
    <viewpoint name="Order priority"><zoom type="fit-width"/></viewpoint></viewpoints>
    <active id="2"/>
    <device-preview><device is-portrait="true" name="Generic Phone" type="Phone"/></device-preview>
    </window>
    {worksheet_window('Monthly cases')}
    {worksheet_window('Order priority')}
    </windows></workbook>"""
    ET.fromstring(xml)
    with ZipFile(out/'CommerceGuard.twbx','w',ZIP_DEFLATED) as archive:
        archive.writestr('CommerceGuard.twb', xml)
        archive.writestr('Data/Cases.csv', view.to_csv(index=False))


if __name__ == '__main__':
    from pathlib import Path
    package(Path(__file__).resolve().parent/'reports')
