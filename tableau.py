"""Generate a portable Tableau workbook with an active Hyper extract."""
from xml.etree import ElementTree as ET
from zipfile import ZipFile, ZIP_DEFLATED
from tempfile import TemporaryDirectory
from pathlib import Path
import pandas as pd
from tableauhyperapi import (Connection, CreateMode, HyperProcess, Inserter,
                             SqlType, TableDefinition, TableName, Telemetry)

EXTRACT = 'Data/Extracts/ReviewQueue.hyper'


def make_extract(view, path):
    types = [SqlType.text()] * 3 + [SqlType.big_int(), SqlType.big_int(), SqlType.double()]
    table = TableDefinition(TableName('Extract', 'Extract'), [
        TableDefinition.Column(name, kind) for name, kind in zip(view.columns, types)
    ])
    rows = [(month, order, result, int(priority), int(cases),
             None if pd.isna(gap) else float(gap))
            for month, order, result, priority, cases, gap in view.itertuples(index=False, name=None)]
    with HyperProcess(Telemetry.DO_NOT_SEND_USAGE_DATA_TO_TABLEAU,
                      parameters={'log_config': ''}) as server:
        with Connection(server.endpoint, str(path), CreateMode.CREATE) as db:
            db.catalog.create_schema('Extract')
            db.catalog.create_table(table)
            with Inserter(db, table) as insert:
                insert.add_rows(rows)
                insert.execute()
        with Connection(server.endpoint, str(path)) as db:
            saved = db.execute_list_query('SELECT * FROM "Extract"."Extract"')
            if sorted(map(tuple, saved)) != sorted(rows):
                raise ValueError('Hyper readback differs from review queue')



def package(out):
    queue = pd.read_csv(out/'Queue.csv')
    view = pd.DataFrame(dict(Month=queue.purchase_date.str[:7], Order=queue.order_id,
                             Result=queue.result, Priority=queue.priority,
                             Cases=1, Gap=queue.gap_brl.abs()))
    metadata = ''
    declarations = ''
    instances = ''
    for i, key in enumerate(view):
        kind = 'string' if i < 3 else ('real' if key == 'Gap' else 'integer')
        role, typ, agg, prefix, suffix = (('dimension','nominal','None','none','nk') if i < 3
                                          else ('measure','quantitative','Sum','sum','qk'))
        remote_type = {'string':129, 'integer':20, 'real':5}[kind]
        metadata += f"""<metadata-record class="column">
          <remote-name>{key}</remote-name><remote-type>{remote_type}</remote-type>
          <local-name>[{key}]</local-name><parent-name>[Extract]</parent-name>
          <remote-alias>{key}</remote-alias><ordinal>{i}</ordinal>
          <local-type>{kind}</local-type><aggregation>{'Count' if i < 3 else 'Sum'}</aggregation>
          </metadata-record>"""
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
    <connection class="federated">
      <named-connections>
        <named-connection caption="Review queue" name="hyper.reviewqueue">
          <connection authentication="auth-none" author-locale="en_US" class="hyper" dbname="{EXTRACT}" default-settings="yes" port="" sslmode="" username="tableau_internal_user"/>
        </named-connection>
      </named-connections>
      <relation connection="hyper.reviewqueue" name="Extract" table="[Extract].[Extract]" type="table"/>
      <metadata-records>{metadata}</metadata-records>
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
    with TemporaryDirectory(dir=out) as folder:
        path = Path(folder)/'ReviewQueue.hyper'
        make_extract(view, path)
        bundle = path.with_suffix('.twbx')
        with ZipFile(bundle,'w',ZIP_DEFLATED) as archive:
            archive.writestr('CommerceGuard-Direct.twb', xml)
            archive.writestr('Data/Cases.csv', view.to_csv(index=False))
            archive.write(path, EXTRACT)
        # Keep previously distributed entry points in sync after a local refresh.
        for name in ('CommerceGuard-Direct.twbx', 'CommerceGuard-Hyper.twbx'):
            alias = out/name
            if alias.exists() or name == 'CommerceGuard-Direct.twbx':
                copy = Path(folder)/name
                copy.write_bytes(bundle.read_bytes())
                copy.replace(alias)
        bundle.replace(out/'CommerceGuard.twbx')


if __name__ == '__main__':
    from pathlib import Path
    package(Path(__file__).resolve().parent/'reports')
