-- check
select quantile_cont(x, 0.5), quantile_cont(x, 0.1), quantile_cont(x, 0.25), quantile_cont(x, 0.75), quantile_cont(x, 0.9), median(x) from (values (-2::decimal(18,0)),(-1::decimal(18,0))) t(x);
-- check
select quantile_cont(x, 0.5), quantile_cont(x, 0.1), quantile_cont(x, 0.25), quantile_cont(x, 0.75), quantile_cont(x, 0.9), median(x) from (values (-3::decimal(18,0)),(-2::decimal(18,0))) t(x);
-- check
select quantile_cont(x, 0.5), quantile_cont(x, 0.1), quantile_cont(x, 0.25), quantile_cont(x, 0.75), quantile_cont(x, 0.9), median(x) from (values (1::decimal(19,0)),(2::decimal(19,0))) t(x);
-- check
select quantile_cont(x, 0.5), quantile_cont(x, 0.1), quantile_cont(x, 0.25), quantile_cont(x, 0.75), quantile_cont(x, 0.9), median(x) from (values (2::decimal(19,0)),(3::decimal(19,0))) t(x);
-- check
select quantile_cont(x, 0.5), quantile_cont(x, 0.1), quantile_cont(x, 0.25), quantile_cont(x, 0.75), quantile_cont(x, 0.9), median(x) from (values (-2::decimal(19,0)),(-1::decimal(19,0))) t(x);
-- check
select quantile_cont(x, 0.5), quantile_cont(x, 0.1), quantile_cont(x, 0.25), quantile_cont(x, 0.75), quantile_cont(x, 0.9), median(x) from (values (-3::decimal(19,0)),(-2::decimal(19,0))) t(x);
-- check
select quantile_cont(x, 0.5), quantile_cont(x, 0.1), quantile_cont(x, 0.25), quantile_cont(x, 0.75), quantile_cont(x, 0.9), median(x) from (values (-1::decimal(19,0)),(0::decimal(19,0))) t(x);
-- check
select quantile_cont(x, 0.5), quantile_cont(x, 0.1), quantile_cont(x, 0.25), quantile_cont(x, 0.75), quantile_cont(x, 0.9), median(x) from (values (0::decimal(19,0)),(1::decimal(19,0))) t(x);
-- check
select quantile_cont(x, 0.5), quantile_cont(x, 0.1), quantile_cont(x, 0.25), quantile_cont(x, 0.75), quantile_cont(x, 0.9), median(x) from (values (-1::decimal(19,0)),(2::decimal(19,0))) t(x);
-- check
select quantile_cont(x, 0.5), quantile_cont(x, 0.1), quantile_cont(x, 0.25), quantile_cont(x, 0.75), quantile_cont(x, 0.9), median(x) from (values (-2::decimal(19,0)),(1::decimal(19,0))) t(x);
-- check
select quantile_cont(x, 0.5), quantile_cont(x, 0.1), quantile_cont(x, 0.25), quantile_cont(x, 0.75), quantile_cont(x, 0.9), median(x) from (values (1::decimal(19,0)),(4::decimal(19,0))) t(x);
-- check
select quantile_cont(x, 0.5), quantile_cont(x, 0.1), quantile_cont(x, 0.25), quantile_cont(x, 0.75), quantile_cont(x, 0.9), median(x) from (values (-4::decimal(19,0)),(-1::decimal(19,0))) t(x);
-- check
select quantile_cont(x, 0.5), quantile_cont(x, 0.1), quantile_cont(x, 0.25), quantile_cont(x, 0.75), quantile_cont(x, 0.9), median(x) from (values (-7::decimal(19,0)),(-2::decimal(19,0))) t(x);
-- check
select quantile_cont(x, 0.5), quantile_cont(x, 0.1), quantile_cont(x, 0.25), quantile_cont(x, 0.75), quantile_cont(x, 0.9), median(x) from (values (10::decimal(19,0)),(17::decimal(19,0))) t(x);
-- check
select quantile_cont(x, 0.5), quantile_cont(x, 0.1), quantile_cont(x, 0.25), quantile_cont(x, 0.75), quantile_cont(x, 0.9), median(x) from (values (1::decimal(38,0)),(2::decimal(38,0))) t(x);
-- check
select quantile_cont(x, 0.5), quantile_cont(x, 0.1), quantile_cont(x, 0.25), quantile_cont(x, 0.75), quantile_cont(x, 0.9), median(x) from (values (2::decimal(38,0)),(3::decimal(38,0))) t(x);
-- check
select quantile_cont(x, 0.5), quantile_cont(x, 0.1), quantile_cont(x, 0.25), quantile_cont(x, 0.75), quantile_cont(x, 0.9), median(x) from (values (-2::decimal(38,0)),(-1::decimal(38,0))) t(x);
-- check
select quantile_cont(x, 0.5), quantile_cont(x, 0.1), quantile_cont(x, 0.25), quantile_cont(x, 0.75), quantile_cont(x, 0.9), median(x) from (values (-3::decimal(38,0)),(-2::decimal(38,0))) t(x);
-- check
select quantile_cont(x, 0.5), quantile_cont(x, 0.1), quantile_cont(x, 0.25), quantile_cont(x, 0.75), quantile_cont(x, 0.9), median(x) from (values (-5::decimal(19,0)),(-1::decimal(19,0))) t(x);
-- check
select quantile_cont(x, 0.5), quantile_cont(x, 0.1), quantile_cont(x, 0.25), quantile_cont(x, 0.75), quantile_cont(x, 0.9), median(x) from (values (-9::decimal(19,0)),(-1::decimal(19,0))) t(x);
-- check
select quantile_cont(x, 0.5), quantile_cont(x, 0.1), quantile_cont(x, 0.25), quantile_cont(x, 0.75), quantile_cont(x, 0.9), median(x) from (values (-6::decimal(19,0)),(2::decimal(19,0))) t(x);
-- check
select quantile_cont(x, 0.5), quantile_cont(x, 0.1), quantile_cont(x, 0.25), quantile_cont(x, 0.75), quantile_cont(x, 0.9), median(x) from (values (-1000000000000::decimal(19,0)),(-2::decimal(19,0))) t(x);
-- check
select quantile_cont(x, 0.5), quantile_cont(x, 0.1), quantile_cont(x, 0.25), quantile_cont(x, 0.75), quantile_cont(x, 0.9), median(x) from (values (-523::decimal(19,0)),(-376::decimal(19,0))) t(x);
-- check
select quantile_cont(x, 0.5), quantile_cont(x, 0.1), quantile_cont(x, 0.25), quantile_cont(x, 0.75), quantile_cont(x, 0.9), median(x) from (values (712383812::decimal(19,0)),(745028706::decimal(19,0))) t(x);
-- check
select quantile_cont(x, 0.5), quantile_cont(x, 0.1), quantile_cont(x, 0.25), quantile_cont(x, 0.75), quantile_cont(x, 0.9), median(x) from (values (-9::decimal(19,0)),(-8::decimal(19,0))) t(x);
-- check
select quantile_cont(x, 0.5), quantile_cont(x, 0.1), quantile_cont(x, 0.25), quantile_cont(x, 0.75), quantile_cont(x, 0.9), median(x) from (values (168395517720707::decimal(19,0)),(459161600424259::decimal(19,0))) t(x);
-- check
select quantile_cont(x, 0.5), quantile_cont(x, 0.1), quantile_cont(x, 0.25), quantile_cont(x, 0.75), quantile_cont(x, 0.9), median(x) from (values (-559608339479388::decimal(19,0)),(-227985208227414::decimal(19,0))) t(x);
-- check
select quantile_cont(x, 0.5), quantile_cont(x, 0.1), quantile_cont(x, 0.25), quantile_cont(x, 0.75), quantile_cont(x, 0.9), median(x) from (values (-4::decimal(19,0)),(3::decimal(19,0))) t(x);
-- check
select quantile_cont(x, 0.5), quantile_cont(x, 0.1), quantile_cont(x, 0.25), quantile_cont(x, 0.75), quantile_cont(x, 0.9), median(x) from (values (-586337628100120::decimal(19,0)),(-18387991185050::decimal(19,0))) t(x);
-- check
select quantile_cont(x, 0.5), quantile_cont(x, 0.1), quantile_cont(x, 0.25), quantile_cont(x, 0.75), quantile_cont(x, 0.9), median(x) from (values (-42725109765389968::decimal(19,0)),(82862627756006266::decimal(19,0))) t(x);
-- check
select quantile_cont(x, 0.5), quantile_cont(x, 0.1), quantile_cont(x, 0.25), quantile_cont(x, 0.75), quantile_cont(x, 0.9) from (values (-5008594019685380::decimal(18,0)),(3449980483972206::decimal(18,0))) t(x);
-- check
select quantile_cont(x, 0.5), quantile_cont(x, 0.1), quantile_cont(x, 0.25), quantile_cont(x, 0.75), quantile_cont(x, 0.9) from (values (-6839827962379853::decimal(18,0)),(5195340001100631::decimal(18,0))) t(x);
-- check
select quantile_cont(x, 0.5), quantile_cont(x, 0.1), quantile_cont(x, 0.25), quantile_cont(x, 0.75), quantile_cont(x, 0.9) from (values (54949086299715052::decimal(18,0)),(65149704873040223::decimal(18,0))) t(x);
-- check
select quantile_cont(x, 0.5), quantile_cont(x, 0.1), quantile_cont(x, 0.25), quantile_cont(x, 0.75), quantile_cont(x, 0.9) from (values (50473241512865910::decimal(18,0)),(62916869510739830::decimal(18,0))) t(x);
-- check
select quantile_cont(x, 0.5), quantile_cont(x, 0.1), quantile_cont(x, 0.25), quantile_cont(x, 0.75), quantile_cont(x, 0.9) from (values (-249618637582603::decimal(19,0)),(23546558803973570::decimal(19,0))) t(x);
-- check
select quantile_cont(x, 0.5), quantile_cont(x, 0.1), quantile_cont(x, 0.25), quantile_cont(x, 0.75), quantile_cont(x, 0.9) from (values (-4932749115428688::decimal(19,0)),(2773330657915159::decimal(19,0))) t(x);
-- check
select quantile_cont(x, 0.5), quantile_cont(x, 0.1), quantile_cont(x, 0.25), quantile_cont(x, 0.75), quantile_cont(x, 0.9) from (values (778132696160568::decimal(19,0)),(934540124698833::decimal(19,0))) t(x);
-- check
select quantile_cont(x, 0.5), quantile_cont(x, 0.1), quantile_cont(x, 0.25), quantile_cont(x, 0.75), quantile_cont(x, 0.9) from (values (-13439182063177179::decimal(19,0)),(56264476199976909::decimal(19,0))) t(x);
-- check
select quantile_cont(x, 0.5), quantile_cont(x, 0.1), quantile_cont(x, 0.25), quantile_cont(x, 0.75), quantile_cont(x, 0.9) from (values (-77296378670292::decimal(38,0)),(325312690090776::decimal(38,0))) t(x);
-- check
select quantile_cont(x, 0.5), quantile_cont(x, 0.1), quantile_cont(x, 0.25), quantile_cont(x, 0.75), quantile_cont(x, 0.9) from (values (-5031363506840688::decimal(38,0)),(6266403648081523::decimal(38,0))) t(x);
-- check
select quantile_cont(x, 0.5), quantile_cont(x, 0.1), quantile_cont(x, 0.25), quantile_cont(x, 0.75), quantile_cont(x, 0.9) from (values (-434263046999490::decimal(38,0)),(917722120124893::decimal(38,0))) t(x);
-- check
select percentile_cont(0.5) within group (order by x desc), quantile_cont(x, -0.5), percentile_cont(0.1) within group (order by x desc), quantile_cont(x, -0.1), percentile_cont(0.25) within group (order by x desc), quantile_cont(x, -0.25), percentile_cont(0.75) within group (order by x desc), quantile_cont(x, -0.75) from (values (-4764913221453343::decimal(18,0)),(5854648340569046::decimal(18,0))) t(x);
-- check
select percentile_cont(0.5) within group (order by x desc), quantile_cont(x, -0.5), percentile_cont(0.1) within group (order by x desc), quantile_cont(x, -0.1), percentile_cont(0.25) within group (order by x desc), quantile_cont(x, -0.25), percentile_cont(0.75) within group (order by x desc), quantile_cont(x, -0.75) from (values (-4108423459051092::decimal(18,0)),(8149801594778911::decimal(18,0))) t(x);
-- check
select percentile_cont(0.5) within group (order by x desc), quantile_cont(x, -0.5), percentile_cont(0.1) within group (order by x desc), quantile_cont(x, -0.1), percentile_cont(0.25) within group (order by x desc), quantile_cont(x, -0.25), percentile_cont(0.75) within group (order by x desc), quantile_cont(x, -0.75) from (values (2078028866135848::decimal(19,0)),(3376269181956608::decimal(19,0))) t(x);
-- check
select percentile_cont(0.5) within group (order by x desc), quantile_cont(x, -0.5), percentile_cont(0.1) within group (order by x desc), quantile_cont(x, -0.1), percentile_cont(0.25) within group (order by x desc), quantile_cont(x, -0.25), percentile_cont(0.75) within group (order by x desc), quantile_cont(x, -0.75) from (values (-6415830072513187::decimal(19,0)),(2237526659202191::decimal(19,0))) t(x);
-- check
select percentile_cont(0.5) within group (order by x desc), quantile_cont(x, -0.5), percentile_cont(0.1) within group (order by x desc), quantile_cont(x, -0.1), percentile_cont(0.25) within group (order by x desc), quantile_cont(x, -0.25), percentile_cont(0.75) within group (order by x desc), quantile_cont(x, -0.75) from (values (-71::decimal(38,0)),(58::decimal(38,0))) t(x);
-- check
select percentile_cont(0.5) within group (order by x desc), quantile_cont(x, 0.5), percentile_cont(0.1) within group (order by x desc), quantile_cont(x, 0.1), percentile_cont(0.25) within group (order by x desc), quantile_cont(x, 0.25), percentile_cont(0.75) within group (order by x desc), quantile_cont(x, 0.75), percentile_cont(0.9) within group (order by x desc), quantile_cont(x, 0.9) from (values (-4758837502400884::decimal(18,0)),(7158236689256380::decimal(18,0))) t(x);
-- check
select percentile_cont(0.5) within group (order by x desc), quantile_cont(x, 0.5), percentile_cont(0.1) within group (order by x desc), quantile_cont(x, 0.1), percentile_cont(0.25) within group (order by x desc), quantile_cont(x, 0.25), percentile_cont(0.75) within group (order by x desc), quantile_cont(x, 0.75), percentile_cont(0.9) within group (order by x desc), quantile_cont(x, 0.9) from (values (-77134359361750281::decimal(18,0)),(55060391611761020::decimal(18,0))) t(x);
-- check
select percentile_cont(0.5) within group (order by x desc), quantile_cont(x, 0.5), percentile_cont(0.1) within group (order by x desc), quantile_cont(x, 0.1), percentile_cont(0.25) within group (order by x desc), quantile_cont(x, 0.25), percentile_cont(0.75) within group (order by x desc), quantile_cont(x, 0.75), percentile_cont(0.9) within group (order by x desc), quantile_cont(x, 0.9) from (values (87537634096259976::decimal(18,0)),(88652150776396851::decimal(18,0))) t(x);
-- check
select percentile_cont(0.5) within group (order by x desc), quantile_cont(x, 0.5), percentile_cont(0.1) within group (order by x desc), quantile_cont(x, 0.1), percentile_cont(0.25) within group (order by x desc), quantile_cont(x, 0.25), percentile_cont(0.75) within group (order by x desc), quantile_cont(x, 0.75), percentile_cont(0.9) within group (order by x desc), quantile_cont(x, 0.9) from (values (-8179797047142519::decimal(18,0)),(5035424659617727::decimal(18,0))) t(x);
-- check
select percentile_cont(0.5) within group (order by x desc), quantile_cont(x, 0.5), percentile_cont(0.1) within group (order by x desc), quantile_cont(x, 0.1), percentile_cont(0.25) within group (order by x desc), quantile_cont(x, 0.25), percentile_cont(0.75) within group (order by x desc), quantile_cont(x, 0.75), percentile_cont(0.9) within group (order by x desc), quantile_cont(x, 0.9) from (values (-68730807718886264::decimal(18,0)),(91424755143501940::decimal(18,0))) t(x);
-- check
select percentile_cont(0.5) within group (order by x desc), quantile_cont(x, 0.5), percentile_cont(0.1) within group (order by x desc), quantile_cont(x, 0.1), percentile_cont(0.25) within group (order by x desc), quantile_cont(x, 0.25), percentile_cont(0.75) within group (order by x desc), quantile_cont(x, 0.75), percentile_cont(0.9) within group (order by x desc), quantile_cont(x, 0.9) from (values (-77261614528833235::decimal(18,0)),(94595382992764710::decimal(18,0))) t(x);
-- check
select percentile_cont(0.5) within group (order by x desc), quantile_cont(x, 0.5), percentile_cont(0.1) within group (order by x desc), quantile_cont(x, 0.1), percentile_cont(0.25) within group (order by x desc), quantile_cont(x, 0.25), percentile_cont(0.75) within group (order by x desc), quantile_cont(x, 0.75), percentile_cont(0.9) within group (order by x desc), quantile_cont(x, 0.9) from (values (-9834959740438563::decimal(19,0)),(-8866334321684857::decimal(19,0))) t(x);
-- check
select percentile_cont(0.5) within group (order by x desc), quantile_cont(x, 0.5), percentile_cont(0.1) within group (order by x desc), quantile_cont(x, 0.1), percentile_cont(0.25) within group (order by x desc), quantile_cont(x, 0.25), percentile_cont(0.75) within group (order by x desc), quantile_cont(x, 0.75), percentile_cont(0.9) within group (order by x desc), quantile_cont(x, 0.9) from (values (-72208698155772439::decimal(19,0)),(89089442536286422::decimal(19,0))) t(x);
-- check
select percentile_cont(0.5) within group (order by x desc), quantile_cont(x, 0.5), percentile_cont(0.1) within group (order by x desc), quantile_cont(x, 0.1), percentile_cont(0.25) within group (order by x desc), quantile_cont(x, 0.25), percentile_cont(0.75) within group (order by x desc), quantile_cont(x, 0.75), percentile_cont(0.9) within group (order by x desc), quantile_cont(x, 0.9) from (values (24513934094207291::decimal(19,0)),(67829215616317852::decimal(19,0))) t(x);
-- check
select percentile_cont(0.5) within group (order by x desc), quantile_cont(x, 0.5), percentile_cont(0.1) within group (order by x desc), quantile_cont(x, 0.1), percentile_cont(0.25) within group (order by x desc), quantile_cont(x, 0.25), percentile_cont(0.75) within group (order by x desc), quantile_cont(x, 0.75), percentile_cont(0.9) within group (order by x desc), quantile_cont(x, 0.9) from (values (1911212994834751::decimal(19,0)),(2617506286694103::decimal(19,0))) t(x);
-- check
select percentile_cont(0.5) within group (order by x desc), quantile_cont(x, 0.5), percentile_cont(0.1) within group (order by x desc), quantile_cont(x, 0.1), percentile_cont(0.25) within group (order by x desc), quantile_cont(x, 0.25), percentile_cont(0.75) within group (order by x desc), quantile_cont(x, 0.75), percentile_cont(0.9) within group (order by x desc), quantile_cont(x, 0.9) from (values (5290770757705904::decimal(19,0)),(7398710359476062::decimal(19,0))) t(x);
-- check
select percentile_cont(0.5) within group (order by x desc), quantile_cont(x, 0.5), percentile_cont(0.1) within group (order by x desc), quantile_cont(x, 0.1), percentile_cont(0.25) within group (order by x desc), quantile_cont(x, 0.25), percentile_cont(0.75) within group (order by x desc), quantile_cont(x, 0.75), percentile_cont(0.9) within group (order by x desc), quantile_cont(x, 0.9) from (values (6157321134649676::decimal(19,0)),(9636036917471269::decimal(19,0))) t(x);
-- check
select percentile_cont(0.5) within group (order by x desc), quantile_cont(x, 0.5), percentile_cont(0.1) within group (order by x desc), quantile_cont(x, 0.1), percentile_cont(0.25) within group (order by x desc), quantile_cont(x, 0.25), percentile_cont(0.75) within group (order by x desc), quantile_cont(x, 0.75), percentile_cont(0.9) within group (order by x desc), quantile_cont(x, 0.9) from (values (1922886357654989::decimal(38,0)),(7608117510492900::decimal(38,0))) t(x);
-- check
select percentile_cont(0.5) within group (order by x desc), quantile_cont(x, 0.5), percentile_cont(0.1) within group (order by x desc), quantile_cont(x, 0.1), percentile_cont(0.25) within group (order by x desc), quantile_cont(x, 0.25), percentile_cont(0.75) within group (order by x desc), quantile_cont(x, 0.75), percentile_cont(0.9) within group (order by x desc), quantile_cont(x, 0.9) from (values (-69754843809172326::decimal(38,0)),(-53007273482410094::decimal(38,0))) t(x);
-- check
select percentile_cont(0.5) within group (order by x desc), quantile_cont(x, 0.5), percentile_cont(0.1) within group (order by x desc), quantile_cont(x, 0.1), percentile_cont(0.25) within group (order by x desc), quantile_cont(x, 0.25), percentile_cont(0.75) within group (order by x desc), quantile_cont(x, 0.75), percentile_cont(0.9) within group (order by x desc), quantile_cont(x, 0.9) from (values (-10930650735353167::decimal(38,0)),(82880189437498904::decimal(38,0))) t(x);
-- check
select percentile_cont(0.5) within group (order by x desc), quantile_cont(x, 0.5), percentile_cont(0.1) within group (order by x desc), quantile_cont(x, 0.1), percentile_cont(0.25) within group (order by x desc), quantile_cont(x, 0.25), percentile_cont(0.75) within group (order by x desc), quantile_cont(x, 0.75), percentile_cont(0.9) within group (order by x desc), quantile_cont(x, 0.9) from (values (-92817169796229213::decimal(38,0)),(14551651329921441::decimal(38,0))) t(x);
-- check
select percentile_cont(0.5) within group (order by x desc), quantile_cont(x, 0.5), percentile_cont(0.1) within group (order by x desc), quantile_cont(x, 0.1), percentile_cont(0.25) within group (order by x desc), quantile_cont(x, 0.25), percentile_cont(0.75) within group (order by x desc), quantile_cont(x, 0.75), percentile_cont(0.9) within group (order by x desc), quantile_cont(x, 0.9) from (values (4748445317376499::decimal(38,0)),(6465289071359827::decimal(38,0))) t(x);
